import requests

USER_TOKEN = "EAA64ZCtllvCQBQA2PFOjBP6Xemhxb7nnZCOLMk9ikkPQoELpK3nMRhGqNMyi7SekVGn51ys87hee3g52o76uLrGSfm4K3hG7deaGio2847ZCzoVAvhEHaePLLsAljsrhz5tVCf8wvSUnWKAmnaZAL0sqrDxs4r1hpRqzTneLcysLtA8liIwgre7BFkWNT71dLYTZBYB9UtAKBZBGRAuZCbLkc86SRDbIL6zZBlakUzWYCbvPaGZBlPBeZCYzwNuO8ej66UmZAMHmQtmpt7BOntO"
PAGE_ID = "836398756232381"

print(f"Token (First 20 chars): {USER_TOKEN[:20]}")

print("🔍 Test d'accès DIRECT avec le User Token...")

# Test 1: Lire le feed avec le Token Utilisateur
url = f"https://graph.facebook.com/v18.0/{PAGE_ID}/feed?access_token={USER_TOKEN}&limit=5"
response = requests.get(url)
data = response.json()

if 'data' in data:
    print("\n✅ SUCCÈS ! Feed accessible avec User Token.")
    print(f"   {len(data['data'])} posts trouvés.")
    for post in data['data']:
        print(f"   - {post.get('message', 'No text')}")
else:
    print(f"\n❌ Échec avec User Token: {data}")

# Test 2: Récupérer le Page Token (pour voir s'il est différent de celui qu'on avait)
print("\n🔍 Récupération d'un nouveau Page Token...")
url_accounts = f"https://graph.facebook.com/v18.0/me/accounts?access_token={USER_TOKEN}"
resp_accounts = requests.get(url_accounts)
data_accounts = resp_accounts.json()
if 'data' in data_accounts:
    for page in data_accounts['data']:
        if page['id'] == PAGE_ID:
            page_token = page['access_token']
            print(f"   Nouveau Page Token: {page_token[:20]}...")
            
            # Test 3: Utiliser ce Page Token
            print("   Test du Nouveau Page Token...")
            url_pt = f"https://graph.facebook.com/v18.0/{PAGE_ID}/feed?access_token={page_token}&limit=1"
            resp_pt = requests.get(url_pt)
            if 'data' in resp_pt.json():
                print("   ✅ Ce Page Token fonctionne aussi !")
            else:
                print(f"   ❌ Ce Page Token a encore échoué: {resp_pt.json()}")
