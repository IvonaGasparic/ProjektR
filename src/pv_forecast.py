import json
from datetime import date
from pathlib import Path 

import pandas as pd
import requests
from scipy.interpolate import PchipInterpolator

MAPA = Path(__file__).resolve().parent.parent
DATA = MAPA / "data" # tu stavim odgovore apija
RESULTS = MAPA / "results" # tu stavljam gotove tablice

def dohvati_podatke(lat, lon, tilt, azimuth, kwp):
    #dohvacam prognozu s forecast solar

    # ako mapa ne postoji - napravim
    DATA.mkdir(exist_ok=True)

    danas = date.today().isoformat()

    #novi dan nova datoteka skoro ko ja
    ime_datoteke = f"forecast_{danas}_{lat}_{lon}_{tilt}_{azimuth}_{kwp}.json"
    putanja_dat = DATA / ime_datoteke

    # ako danasnja datoteka vec postoji onda je samo trebam procitati
    if putanja_dat.exists():
        tekst = putanja_dat.read_text()
        return json.loads(tekst) # json u dictionary

    # ako nema te datoteke onda zovem api da mi pošalje podatke
    url = f"https://api.forecast.solar/estimate/{lat}/{lon}/{tilt}/{azimuth}/{kwp}"
    odgovor = requests.get(url, timeout=40)
    odgovor.raise_for_status() # ak je greska ne treba mi
    podaci = odgovor.json() #rjecnik

    putanja_dat.write_text(json.dumps(podaci))
    return podaci

# pretvorba u podatke svakih 15 min
def na_15_min(podaci):
    #uzima odgovor apija i vrati tablicu s podacima svakih 15 minuta
    # stupci su mi snaga u kw i energija u kwh

    zona = podaci["message"]["info"]["timezone"]

    #snaga u wattima
    snaga = pd.Series(podaci["result"]["watts"], dtype=float)

    vremena = pd.to_datetime(snaga.index)
    snaga.index = vremena.tz_localize(zona, ambiguous="NaT", nonexistent="shift_forward")

    #maknem prazna vremena 
    snaga = snaga[snaga.index.notna()]
    snaga = snaga.sort_index()

    prva_tocka = snaga.index[0]
    zadnja_tocka = snaga.index[-1]
    nova_vremena = pd.date_range(
        start=prva_tocka.ceil("15min"), 
        end=zadnja_tocka.floor("15min"),
        freq="15min",
    )

    x_stare = (snaga.index - prva_tocka).total_seconds().to_numpy()
    x_nove = (nova_vremena - prva_tocka).total_seconds().to_numpy()
    y_stare = snaga.to_numpy()

    interpolator = PchipInterpolator(x_stare, y_stare)
    nova_snaga = interpolator(x_nove)

    nova_snaga = nova_snaga.clip(min=0)

    tablica = pd.DataFrame({"snaga_kW": nova_snaga / 1000}, index=nova_vremena)

    tablica["energija_kWh"] = tablica["snaga_kW"] * 0.25
    return tablica

def za_dan(tablica, datum, zona):
    pocetak = pd.Timestamp(datum).tz_localize(zona)
    pocetak_sljedeceg = (pd.Timestamp(datum) + pd.Timedelta(days=1)).tz_localize(zona)

    svi_intervali = pd.date_range(pocetak, pocetak_sljedeceg, freq="15min", inclusive="left")

    tablica_dana = tablica.reindex(svi_intervali)
    tablica_dana = tablica_dana.fillna(0)
    return tablica_dana

if __name__ == "__main__":
    #ovo su neki probni podaci
    LAT = 45.80      # geografska širina
    LON = 15.97      # geografska dužina
    TILT = 30        # nagib panela
    AZIMUTH = 0      # 0 = jug
    KWP = 10         # snaga sustava u kWp

    podaci = dohvati_podatke(LAT, LON, TILT, AZIMUTH, KWP)
    zona= podaci["message"]["info"]["timezone"]

    tablica = na_15_min(podaci)

    sada = pd.Timestamp.now(zona)
    sutra = (sada + pd.Timedelta(days=1)).strftime("%Y-%m-%d")

    dan = za_dan(tablica, sutra, zona)

    RESULTS.mkdir(exist_ok=True)
    dan.to_csv(RESULTS / f"pv_{sutra}.csv")

    print(f"Datum: {sutra}, intervala: {len(dan)}")
    print(f"ukupna energija: {dan['energija_kWh'].sum():.2f} kWh")
    print(f"najveca snaga: {dan['snaga_kW'].max():.2f}")
