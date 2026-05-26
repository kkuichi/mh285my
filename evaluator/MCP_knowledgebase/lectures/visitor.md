Visitor:
    • Visitor podobne ako Iterator umožňuje pristupovať k prvkom zložených objektov
    • Používa sa ak chceme pristupovať k zložitej štruktúre zloženej rekurzívne z rôznych typov
    • Rozhranie Visitor definuje metódu "navštív(prvok)" pre jednotlivé typy prvkov štruktúry
        – Akcia ktorá sa má nad prvkom vykonať
    • Objekt štruktúry definuje metódu "príjmi(Visitor)" ktorá prechádza prvkami a volá metódy "navštív"(prvok)"
        – Definuje, ktoré a v akom poradí sa prvky navštívia
    
Priklad:
    public class PriecinokVisitor {
        public void navstivPriecinok(Priecinok priecinok) {
            // akcia ktorá sa má vykonať pre priečinok
            System.out.println("priečinok: " + priecinok.nazov);
            System.out.println("počet súborov: " +
            pricinok.subory.size());
        }
        public void navstivSubor(Subor subor) {
            // akcia ktorá sa má vykonať pre súbor
            System.out.println("súbor: " + subor.nazov);
        }
    }

    public class Priecinok {
        ...
        public void prijmi(PriecinokVisitor visitor) {
            // najprv navštívime seba
                visitor.navstivPriecinok(this);
            // potom všetky súbory
            for (Subor subor : subory) {
                visitor.navstivSubor(subor);
            }
            // a nakoniec rekurzívne všetky podpriečinky
            for (Priecinok podpriecinok : podpriecinky) {
                priecinok.prijmi(visitor);
            }
        }
    }