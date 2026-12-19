import os
from dotenv import load_dotenv
import pandas as pd
from entsoe import EntsoePandasClient

load_dotenv()
API_KLJUC = os.getenv("ENTSOE_TOKEN")

#sutrasnji datum
danas = pd.Timestamp.now(tz="Europe/Zagreb").normalize()
start = danas + pd.Timedelta(days=1)
end = start + pd.Timedelta(days=1)
datum = start.strftime("%Y-%m-%d")

#dohvat cijena za hr
klijent = EntsoePandasClient(api_key=API_KLJUC)
cijene = klijent.query_day_ahead_prices("HR", start=start, end=end)

cijene.index = cijene.index.tz_localize(None)

print("Broj vrijednosti:", len(cijene))

cijene.to_csv("data/cijene_" + datum + ".csv", header=["cijena_EUR_MWh"])

