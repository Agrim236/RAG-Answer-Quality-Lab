import json, os, time, urllib.parse, urllib.request
import ssl
import certifi
titles = """Indian Space Research Organisation
Chandrayaan programme
Chandrayaan-1
Chandrayaan-2
Chandrayaan-3
Mars Orbiter Mission
Aditya-L1
Gaganyaan
Astrosat
Aryabhata (satellite)
Bhaskara (satellite)
Rohini (satellite)
Polar Satellite Launch Vehicle
Geosynchronous Satellite Launch Vehicle
LVM3
SLV-3
Small Satellite Launch Vehicle
NavIC
Indian National Satellite System
Satish Dhawan Space Centre
Vikram Sarabhai
Satish Dhawan
Rakesh Sharma
XPoSat""".split("\n")

os.makedirs("data", exist_ok=True)
for title in titles:
    filename = title.replace("/", "-")
    filepath = f"data/{filename}.txt"

    if os.path.exists(filepath):
        print("Already downloaded:", title)
        continue
    query = urllib.parse.urlencode({
        "action": "query", "prop": "extracts", "explaintext": 1,
        "redirects": 1, "format": "json", "titles": title})
    request = urllib.request.Request(
        "https://en.wikipedia.org/w/api.php?" + query,
        headers={"User-Agent": "space-rag student project"})
    context = ssl.create_default_context(
    cafile=certifi.where()
)

    with urllib.request.urlopen(request, context=context) as response:
        page = next(iter(json.load(response)["query"]["pages"].values()))
        text = page.get("extract", "")
    if text:
        with open(f"data/{title}.txt", "w", encoding="utf-8") as f:
            f.write(text)
        print("saved", title, len(text.split()), "words")
    else:
        print("NOT FOUND", title)
    time.sleep(1)