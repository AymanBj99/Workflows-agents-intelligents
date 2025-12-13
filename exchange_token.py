"""
Script d'échange de token : User Token -> Page Token
"""
import requests

# Token Utilisateur fourni
USER_TOKEN = "EAA64ZCtllvCQBQA2PFOjBP6Xemhxb7nnZCOLMk9ikkPQoELpK3nMRhGqNMyi7SekVGn51ys87hee3g52o76uLrGSfm4K3hG7deaGio2847ZCzoVAvhEHaePLLsAljsrhz5tVCf8wvSUnWKAmnaZAL0sqrDxs4r1hpRqzTneLcysLtA8liIwgre7BFkWNT71dLYTZBYB9UtAKBZBGRAuZCbLkc86SRDbIL6zZBlakUzWYCbvPaGZBlPBeZCYzwNuO8ej66UmZAMHmQtmpt7BOntO"

print("🔍 Analyse du token utilisateur...")

# 1. Lister les pages et leurs tokens
url = f"https://graph.facebook.com/v18.0/me/accounts?access_token={USER_TOKEN}&fields=name,access_token,id,tasks"

try:
    response = requests.get(url, timeout=10)
    data = response.json()
    
    if 'data' in data:
        print(f"\n✅ {len(data['data'])} Page(s) trouvée(s) :")
        for page in data['data']:
            print(f"\n📄 Page : {page['name']}")
            print(f"   ID   : {page['id']}")
            print(f"   Token: {page.get('access_token')[:30]}...")
            
            # Vérifier les permissions de ce token de page en essayant de lire les posts
            page_token = page.get('access_token')
            page_id = page.get('id')
            
            test_url = f"https://graph.facebook.com/v18.0/{page_id}/feed?access_token={page_token}&limit=1"
            test_resp = requests.get(test_url)
            
            if test_resp.status_code == 200:
                print("   ✅ Permissions OK (Lecture du feed réussie)")
                print(f"   👉 ID À UTILISER : {page_id}")
                print(f"   👉 TOKEN À UTILISER : {page_token}")
            else:
                print(f"   ❌ Erreur permission : {test_resp.json().get('error', {}).get('message')}")
                
    else:
        print(f"\n❌ Erreur API : {data}")

except Exception as e:
    print(f"\n❌ Erreur script : {e}")
