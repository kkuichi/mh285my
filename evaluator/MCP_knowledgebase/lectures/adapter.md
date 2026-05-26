Adapter:
    • Umožňuje zmeniť rozhranie, ktoré implementuje objekt na iné
    rozhranie ktoré očakáva klient.
    • Je možné dosiahnuť lepšiu znovupoužitelnosť kódu

Priklad:
    public class SmsAdapter implements NotifikacnaSluzba {
        private SmsBrana brana = new SmsBrana();
        
        @Override
        public void odosli(Sprava sprava) {
            String text = sprava.text;
            String tel = sprava.pouzivatel.getTelCislo();
            brana.posli(tel, text);
        }
    }
