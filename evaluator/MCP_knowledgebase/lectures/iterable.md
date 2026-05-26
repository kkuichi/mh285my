Iterable:
    • Ak objekt poskytuje pre iterovanie svojich prvkov Iterator, mal by implementovať rozhranie Iterable<E>
        – Iterator<E> iterator()
    • Takéto objekty potom môžeme jednoducho iterovať pomocou cyklu for:
        for (E prvok : objekt) {
        ...
        }
    • Všetky štandardné kolekcie v Jave implementujú Iterable

Priklad:
    public class IteratorPrepojeni implements Iterator<Uzol> {
        private int pozicia = 0;
        private Uzol uzol;
        public IteratorPrepojeni(Uzol Uzol) {
            this.uzol = uzol;
        }
        @Override
        public boolean hasNext() {
            return pozicia < uzol.prepojenia.length;
        }
        @Override
        public Uzol next() {
            Uzol aktualny = uzol.prepojenia[pozicia];
            pozicia++;
            return aktualny;
        }
    }

    public class Uzol implements Iterable<Uzol> {
        protected Uzol[] prepojenia;
        public Uzol(Uzol[] prepojenia) {
            this.prepojenia = prepojenia;
        }
        @Override
        public Iterator<Uzol> iterator() {
            return new IteratorPrepojeni(this);
        }
    }
    ...
    for (Uzol prepojenie : uzol) {
        ...
    }