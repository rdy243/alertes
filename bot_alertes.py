"""
Bot Telegram personnel d'alertes techniques, version GitHub Actions.
Le script s'exécute une fois à chaque lancement (toutes les 15 min via GitHub).
Données : API publique Coinbase (crypto, sans clé).
Ce ne sont PAS des conseils financiers ni des signaux garantis.
"""
import os
import time
import requests

TOKEN = os.environ["TELEGRAM_TOKEN"]
CHAT_ID = os.environ["TELEGRAM_CHAT_ID"]
SYMBOLES = ["BTC-USD", "ETH-USD", "SOL-USD"]
GRANULARITE = 900  # secondes : 60, 300, 900, 3600, 21600 ou 86400
RSI_BAS, RSI_HAUT = 30, 70
AVERTISSEMENT = "⚠️ Indication technique, pas un conseil. Aucun indicateur n'est fiable à 100 %."


def envoyer(texte):
    requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage",
                  data={"chat_id": CHAT_ID, "text": texte}, timeout=10)


def cours_cloture(symbole):
    url = f"https://api.exchange.coinbase.com/products/{symbole}/candles"
    r = requests.get(url, params={"granularity": GRANULARITE}, timeout=10)
    r.raise_for_status()
    maintenant = time.time()
    # format : [temps, bas, haut, ouverture, clôture, volume], du plus récent au plus ancien
    closes = [b[4] for b in r.json() if b[0] + GRANULARITE <= maintenant]
    return list(reversed(closes))[-100:]


def ema(valeurs, periode):
    k = 2 / (periode + 1)
    res = [valeurs[0]]
    for v in valeurs[1:]:
        res.append(v * k + res[-1] * (1 - k))
    return res


def rsi(valeurs, periode=14):
    gains = [max(valeurs[i] - valeurs[i - 1], 0) for i in range(1, len(valeurs))]
    pertes = [max(valeurs[i - 1] - valeurs[i], 0) for i in range(1, len(valeurs))]
    mg, mp = sum(gains[:periode]) / periode, sum(pertes[:periode]) / periode
    serie = []
    for g, p in zip(gains[periode:], pertes[periode:]):
        mg = (mg * (periode - 1) + g) / periode
        mp = (mp * (periode - 1) + p) / periode
        serie.append(100.0 if mp == 0 else 100 - 100 / (1 + mg / mp))
    return serie


def analyser(symbole):
    prix = cours_cloture(symbole)
    r, e9, e21 = rsi(prix), ema(prix, 9), ema(prix, 21)
    alertes = []
    if r[-2] >= RSI_BAS > r[-1]:
        alertes.append(f"RSI passe sous {RSI_BAS} ({r[-1]:.1f}) : zone de survente")
    if r[-2] <= RSI_HAUT < r[-1]:
        alertes.append(f"RSI passe au-dessus de {RSI_HAUT} ({r[-1]:.1f}) : zone de surachat")
    if e9[-2] <= e21[-2] and e9[-1] > e21[-1]:
        alertes.append("EMA 9 croise au-dessus de l'EMA 21 (tendance haussière possible)")
    if e9[-2] >= e21[-2] and e9[-1] < e21[-1]:
        alertes.append("EMA 9 croise sous l'EMA 21 (tendance baissière possible)")
    return prix[-1], alertes


if __name__ == "__main__":
    for s in SYMBOLES:
        try:
            prix, alertes = analyser(s)
            for a in alertes:
                envoyer(f"📊 {s} | {GRANULARITE // 60} min | {prix:g}\n{a}\n\n{AVERTISSEMENT}")
            print(s, prix, alertes or "aucune alerte")
        except Exception as e:
            print(f"Erreur sur {s} :", e)
