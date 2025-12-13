import requests

# TOKEN UTILISATEUR (celui qui a échoué à l'échange)
TOKEN = "EAA64ZCtllvCQBQA2PFOjBP6Xemhxb7nnZCOLMk9ikkPQoELpK3nMRhGqNMyi7SekVGn51ys87hee3g52o76uLrGSfm4K3hG7deaGio2847ZCzoVAvhEHaePLLsAljsrhz5tVCf8wvSUnWKAmnaZAL0sqrDxs4r1hpRqzTneLcysLtA8liIwgre7BFkWNT71dLYTZBYB9UtAKBZBGRAuZCbLkc86SRDbIL6zZBlakUzWYCbvPaGZBlPBeZCYzwNuO8ej66UmZAMHmQtmpt7BOntO"

print("🔍 Vérification des permissions du token UTILISATEUR...")

url = f"https://graph.facebook.com/v18.0/me/permissions?access_token={TOKEN}"
try:
    response = requests.get(url, timeout=10)
    data = response.json()
    
    if 'data' in data:
        print("\n✅ Permissions accordées :")
        for perm in data['data']:
            status = perm.get('status')
            print(f"   - {perm.get('permission')} ({status})")
            
        # Vérifions spécifiquement pages_read_engagement
        perms = [p.get('permission') for p in data['data'] if p.get('status') == 'granted']
        if 'pages_read_engagement' not in perms:
            print("\n❌ ALERTE : 'pages_read_engagement' est MANQUANT ou NON ACCORDÉ !")
    else:
        print(f"\n❌ Erreur: {data}")

except Exception as e:
    print(f"\n❌ Erreur: {e}")
