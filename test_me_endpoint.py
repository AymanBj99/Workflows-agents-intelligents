import requests

# Le Page Token récupéré dynamiquement (via le script précédent)
# Je le hardcode ici car je l'ai vu dans les logs précédents
PAGE_TOKEN = "EAA64ZCtllvCQBQHvVHCn5ZCW4ZAqK2H6QjI0C3gV8R6U9oXv5p0D7dZCZATk5ZAZB1vC1QZC8ZCZC2ZCZC2ZCZC2ZCZC2ZCZC2ZCZC2ZCZC2ZCZC2ZCZC2ZCZC2ZCZC2ZCZC2ZCZC2"
# Note: I need the actual full token from the log... 
# Actually, I'll copy the USER TOKEN again and fetch it fresh to be safe.

USER_TOKEN = "EAA64ZCtllvCQBQA2PFOjBP6Xemhxb7nnZCOLMk9ikkPQoELpK3nMRhGqNMyi7SekVGn51ys87hee3g52o76uLrGSfm4K3hG7deaGio2847ZCzoVAvhEHaePLLsAljsrhz5tVCf8wvSUnWKAmnaZAL0sqrDxs4r1hpRqzTneLcysLtA8liIwgre7BFkWNT71dLYTZBYB9UtAKBZBGRAuZCbLkc86SRDbIL6zZBlakUzWYCbvPaGZBlPBeZCYzwNuO8ej66UmZAMHmQtmpt7BOntO"
PAGE_ID = "836398756232381"

print("🔍 Récupération Page Token frais...")
url_accounts = f"https://graph.facebook.com/v18.0/me/accounts?access_token={USER_TOKEN}"
try:
    resp = requests.get(url_accounts)
    data = resp.json()
    page_token = None
    if 'data' in data:
        for page in data['data']:
            if page['id'] == PAGE_ID:
                page_token = page['access_token']
                break
    
    if page_token:
        print("✅ Token trouvé. Test de /me/feed...")
        # Utiliser 'me' car avec un Page Token, 'me' EST la page
        url = f"https://graph.facebook.com/v18.0/me/feed?access_token={page_token}"
        r = requests.get(url)
        print(f"Code: {r.status_code}")
        print(f"Réponse: {r.json()}")
    else:
        print("❌ Impossible de trouver le Page Token dans accounts")

except Exception as e:
    print(f"❌ Erreur: {e}")
