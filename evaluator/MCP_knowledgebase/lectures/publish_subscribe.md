Publish/Subscribe:
    • Chceme upozorniť iný objekt (pozorovateľa), že sa zmenil stav pozorovaného objektu, alebo že došlo k nejakej udalosti
    • Pozorovateľ sa môže dynamicky prihlásiť k odoberaniu udalostí počas behu programu
        – Jeden objekt môže byť pozorovaný viacerými pozorovateľmi
        – Jeden pozorovateľ môže pozorovať stav viacerých objektov

Priklad:
    public class Dom {
        ...
        private List<DomObserver> pozorovatelia = new LinkedList<>();
        public void zaregistruj(DomObserver pozorovatel) {
            pozorovatelia.add(pozorovatel);
        }
        public void odregistruj(DomObserver pozorovatel) {
            pozorovatelia.remove(pozorovatel);
        }
        protected void upozorni(String udalost) {
            // upozorníme pozorovateľov o udalosti
            for (DomObserver pozorovatel : pozorovatelia) {
                pozorovatel.spracuj(udalost, this);
            }
        }
    }

    public class Dom {
        ...
        public void zapniSvetlo() {
            svetlo.zapni()
            upozorni("svetlo-zapnute");
        }
        public void vypniSvetlo() {
            svetlo.vypni()
            upozorni("svetlo-vypnute");
        }
        public void zamkni() {
            zamok.zamkni()
            upozorni("zamknute");
        }
        ...
    }

    public class JednoduchyObserver implements DomObserver {
        @Override
        public void spracuj(String udalost, Dom dom) {
            System.out.println(udalost);
        }
    }

    public class PrichodOdchod implements DomObserver {
        @Override
        public void spracuj(String udalost, Dom dom) {
            if ("odomknute".equals(udalost)) {
                dom.zapniSvetlo();
            } else if ("zamknute".equals(udalost)) {
                dom.vypniSvetlo();
            }
        }
    }

    Dom dom1 = new Dom();
    Dom dom2 = new Dom();
    DomObserver pozorovatel1 = new JednoduchyObserver();
    DomObsercer pozorovatel2 = new PrichodOdchod();
    dom1.zaregistruj(pozorovatel1);
    dom1.zaregistruj(pozorovatel2);
    // pre dom2 zaregistrujeme iba JednoduchyObserver
    dom2.zaregistruj(pozorovatel1);
    ...
    // ak už nechceme ovládanie po príchode a odchode
    // odregistrujeme PrichodOdchod
    dom1.odregistruj(pozorovatel2);