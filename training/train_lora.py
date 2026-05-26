"""
LoRA trenovanie.

Skript nacita JSONL data vo formate chatovych sprav, natrenuje LoRA adapter
a ulozi ho priamo do vystupneho adresara.
"""

import argparse
import json
import logging
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_ADAPTER_DIR = BASE_DIR / "lora_output" / "adapter"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Natrenuje LoRA adapter a ulozi ho.")
    parser.add_argument("--data", required=True, help="Cesta k treningovemu JSONL suboru")
    parser.add_argument("--model", default="openai/gpt-oss-20b", help="HuggingFace model")
    parser.add_argument("--output_dir", default=str(DEFAULT_ADAPTER_DIR), help="Adresar, kam sa ulozi adapter")
    parser.add_argument("--epochs", type=int, default=2, help="Pocet epoch")
    parser.add_argument("--batch_size", type=int, default=1, help="Velkost davky na zariadenie")
    parser.add_argument("--grad_accum", type=int, default=16, help="Akumulacia gradientu")
    parser.add_argument("--lr", type=float, default=5e-5, help="Learning rate")
    parser.add_argument("--max_seq_len", type=int, default=8192, help="Maximalna dlzka prikladu v tokenoch")
    parser.add_argument("--lora_r", type=int, default=16, help="LoRA rank")
    parser.add_argument("--lora_alpha", type=int, default=32, help="LoRA alpha")
    parser.add_argument("--lora_dropout", type=float, default=0.1, help="LoRA dropout")
    parser.add_argument("--dequantize", action="store_true", help="Dekvantizovat MXFP4 vahy do bf16")
    return parser.parse_args()


def load_training_dataset(data_path: Path, tokenizer, max_seq_len: int):
    """Nacita JSONL chat data a pripravi labels iba pre odpoved asistenta."""
    from datasets import Dataset

    records = []
    skipped = 0

    with data_path.open("r", encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, start=1):
            line = line.strip()
            if not line:
                continue

            try:
                item = json.loads(line)
            except json.JSONDecodeError as error:
                log.warning("Riadok %s: neplatny JSON (%s)", line_number, error)
                skipped += 1
                continue

            messages = item.get("messages")
            if not messages or messages[-1].get("role") != "assistant":
                log.warning("Riadok %s: chyba odpoved asistenta, preskakujem", line_number)
                skipped += 1
                continue

            # Full text obsahuje prompt aj cielovu odpoved asistenta.
            full_text = tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=False,
            )
            
            prompt_text = tokenizer.apply_chat_template(
                messages[:-1],
                tokenize=False,
                add_generation_prompt=True,
            )

            full_tokens = tokenizer(
                full_text,
                truncation=True,
                max_length=max_seq_len,
                add_special_tokens=False,
            )
            prompt_tokens = tokenizer(
                prompt_text,
                truncation=True,
                max_length=max_seq_len,
                add_special_tokens=False,
            )

            input_ids = full_tokens["input_ids"]
            prompt_length = min(len(prompt_tokens["input_ids"]), len(input_ids))
            if prompt_length >= len(input_ids):
                skipped += 1
                continue

            # Tokeny promptu su v labeloch zamaskovane hodnotou -100, aby ich loss ignoroval.
            labels = input_ids.copy()
            labels[:prompt_length] = [-100] * prompt_length

            records.append(
                {
                    "input_ids": input_ids,
                    "attention_mask": full_tokens["attention_mask"],
                    "labels": labels,
                }
            )

    if not records:
        raise ValueError("Nenasli sa ziadne platne treningove zaznamy.")

    log.info("Nacitanych zaznamov: %s, preskocenych: %s", len(records), skipped)
    return Dataset.from_list(records)


class DataCollator:
    """Dynamicky zarovna batch a zachova -100 masku v labeloch."""

    def __init__(self, tokenizer):
        self.tokenizer = tokenizer

    def __call__(self, features: list[dict]) -> dict:
        import torch

        input_ids = [torch.tensor(item["input_ids"], dtype=torch.long) for item in features]
        attention_masks = [torch.tensor(item["attention_mask"], dtype=torch.long) for item in features]
        labels = [torch.tensor(item["labels"], dtype=torch.long) for item in features]

        return {
            "input_ids": torch.nn.utils.rnn.pad_sequence(
                input_ids,
                batch_first=True,
                padding_value=self.tokenizer.pad_token_id,
            ),
            "attention_mask": torch.nn.utils.rnn.pad_sequence(
                attention_masks,
                batch_first=True,
                padding_value=0,
            ),
            "labels": torch.nn.utils.rnn.pad_sequence(
                labels,
                batch_first=True,
                padding_value=-100,
            ),
        }


def prepare_model_for_lora(model):
    """Zmrazi povodny model a necha trenovatelne iba LoRA vahy."""
    for parameter in model.parameters():
        parameter.requires_grad = False

    if hasattr(model, "gradient_checkpointing_enable"):
        model.gradient_checkpointing_enable()

    if hasattr(model, "enable_input_require_grads"):
        model.enable_input_require_grads()

    return model


def find_lora_targets(model) -> list[str]:
    """Najde linearne vrstvy, na ktore sa pripoji LoRA adapter."""
    import torch

    # Pouzijeme nazvy poslednych casti modulov, pretoze PEFT cieli vrstvy podla tychto mien.
    target_names = {
        name.split(".")[-1]
        for name, module in model.named_modules()
        if isinstance(module, torch.nn.Linear)
    }
    target_names.discard("lm_head")

    if not target_names:
        raise ValueError("Nenasli sa linearne vrstvy pre LoRA.")

    targets = sorted(target_names)
    log.info("LoRA vrstvy: %s", ", ".join(targets))
    return targets


def load_base_model(model_name: str, dequantize: bool):
    """Nacita model v bf16 a podla potreby nastavi MXFP4 dequantizaciu."""
    import torch
    from transformers import AutoModelForCausalLM

    model_kwargs = {
        "dtype": torch.bfloat16,
        "device_map": "auto",
        "trust_remote_code": True,
        "low_cpu_mem_usage": True,
    }

    try:
        from transformers import Mxfp4Config

        # GPT-OSS modely su distribuovane v MXFP4; pri treningu LoRA sa casto dekvantizuju.
        model_kwargs["quantization_config"] = Mxfp4Config(dequantize=dequantize)
        log.info("MXFP4 dequantize: %s", dequantize)
    except ImportError:
        pass

    return AutoModelForCausalLM.from_pretrained(model_name, **model_kwargs)


def main() -> None:
    args = parse_args()

    data_path = Path(args.data)
    if not data_path.exists():
        raise FileNotFoundError(f"Treningove data neexistuju: {data_path}")

    adapter_dir = Path(args.output_dir)
    adapter_dir.mkdir(parents=True, exist_ok=True)

    import torch
    from peft import LoraConfig, get_peft_model
    from transformers import AutoTokenizer, Trainer, TrainingArguments

    dequantize = args.dequantize or "gpt-oss" in args.model.lower() or "gptoss" in args.model.lower()

    log.info("Model: %s", args.model)
    log.info("Data: %s", data_path)
    log.info("Adapter: %s", adapter_dir)

    tokenizer = AutoTokenizer.from_pretrained(args.model, trust_remote_code=True)
    if tokenizer.pad_token is None:
        tokenizer.pad_token = tokenizer.eos_token
    tokenizer.padding_side = "right"

    dataset = load_training_dataset(data_path, tokenizer, args.max_seq_len)

    model = load_base_model(args.model, dequantize=dequantize)
    model.config.use_cache = False
    model = prepare_model_for_lora(model)

    lora_config = LoraConfig(
        r=args.lora_r,
        lora_alpha=args.lora_alpha,
        lora_dropout=args.lora_dropout,
        bias="none",
        task_type="CAUSAL_LM",
        target_modules=find_lora_targets(model),
    )
    model = get_peft_model(model, lora_config)
    model.print_trainable_parameters()

    training_args = TrainingArguments(
        output_dir=str(adapter_dir),
        overwrite_output_dir=True,
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        gradient_accumulation_steps=args.grad_accum,
        learning_rate=args.lr,
        lr_scheduler_type="cosine",
        warmup_ratio=0.05,
        bf16=torch.cuda.is_available(),
        fp16=False,
        logging_steps=10,
        save_strategy="no",
        remove_unused_columns=False,
        report_to="none",
        optim="adamw_torch_fused" if torch.cuda.is_available() else "adamw_torch",
        gradient_checkpointing=True,
    )

    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=dataset,
        data_collator=DataCollator(tokenizer),
    )

    log.info("Spustam LoRA trenovanie...")
    trainer.train()

    log.info("Ukladam adapter do: %s", adapter_dir)
    trainer.model.save_pretrained(str(adapter_dir))
    tokenizer.save_pretrained(str(adapter_dir))
    log.info("Hotovo.")


if __name__ == "__main__":
    main()
