Decorator:
    • Chceme upraviť funkčnosť existujúceho rozhrania dynamicky počas behu programu
    • Na rozdiel od vzoru Adapter, Decorator poskytuje to isté rozhranie ako pôvodný objekt
    – Pre nezmenené metódy deleguje volanie na pôvodný objekt

Priklad:
    public class ZamknutyZamok implements Zamok { 
        // Decorator implementuje pôvodné rozhranie
        private Zamok zamok;
        public Zamok(Zamok zamok) {
            this.zamok = zamok;
        }

        @Override
        public void zamkni() {
            // Nezmenené volanie sa deleguje na pôvodný objekt
            this.zamok.zamkni();
        }
        
        @Override
        public void odomkni() {
            throw new UnsupportedOperationException(
            "nie je možné odomknúť");
        }
    }