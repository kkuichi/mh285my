Builder:
    • Flexibilné vytváranie zložitých objektov
    • Builder je trieda ktorá poskytuje:
        – Metódy pre inicializáciu jednotlivých častí komplexného
        objektu
        – Metódu ktorá vráti výsledný objekt po skončený
        inicializácie

Priklad:
    public class DokumentBuilder {
        private String text = "";
        public DokumentBuilder nadpis(String s) {
            text += ("*** " + s + " ***\n");
            return this;
        }
        public DokumentBuilder odstavec(String s) {
            text += (s + "\n");
            return this;
        }
        public Dokument koniecDokumentu() {
            Dokument dokument = new Dokument(text);
            text = "";
            return dokument;
        }
    }

    DokumentBuilder builder = new DokumentBuilder();
    Dokument dokument1 = builder.
        nadpis("Prvá kapitola").
        odstavec("Text ...").
        odstavec("Text ...").
        nadpis("Druhá kapitola").
        odstavec("Text ...").
        koniecDokumentu();

    Dokument dokument2 = builder.
        nadpis("Kapitola 1").
        odstavec("Text ...).
        koniecDokumentu();
