# Zdrave namirnice: dnevne cijene

Službene dnevne cijene hrvatskih trgovačkih lanaca, sažete po barkodu za aplikaciju Zdrave namirnice.

## Izvor

Trgovci od 1. 10. 2026. moraju svaki dan do 8:00 objaviti cjenike u strojno čitljivom obliku i dopustiti njihovo automatsko preuzimanje ([Odluka o objavi cjenika proizvoda i usluga, NN 101/2026](https://narodne-novine.nn.hr/clanci/sluzbeni/2026_09_101_1213.html)). Cjenike preuzima crawler [cijene-api](https://github.com/senko/cijene-api) (AGPL-3.0), korišten nepromijenjen. Cijene su informativne; mjerodavna je cijena u trgovini.

Lanci: Konzum, Lidl, Spar, Kaufland, Plodine, Studenac, Tommy, Eurospin, dm, KTC.

## Format

Grana `cijene`, mapa `v1/`:

- `00.csv` … `99.csv`: skupina po zadnje dvije znamenke barkoda. Prvi redak `# datum=GGGG-MM-DD`, zatim `barcode,chain,min,median,max,stores,promo`.
  - cijena = akcijska ako postoji, inače MPC, u eurima
  - `min`, `median`, `max` preko svih trgovina lanca; `stores` broj trgovina; `promo` = 1 ako je akcija u barem jednoj trgovini
  - barkod bez vodećih nula; retci istog barkoda poredani od najjeftinijeg lanca
- `meta.json`: datum i broj trgovina i barkodova po lancu.

Primjer: `https://raw.githubusercontent.com/domi4545/zdrave-namirnice-cijene/cijene/v1/32.csv`

## Rad

`.github/workflows/cijene.yml` radi svaki dan u 7:30 UTC (svaki lanac u zasebnom poslu), a grana `cijene` se svaki put prepiše. Testovi: `python3 -m unittest discover -s tests`.
