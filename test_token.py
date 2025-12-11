"""
Test rapide de validation du token Facebook
"""
import requests

# Nouveau token fourni par l'utilisateur
TOKEN = "EAA64ZCtllvCQBQMGPJ1IA6LtbouZC3cYOZAsjahoxSvH3kj1wXIT4EcHQs9Fxni4ajTzb2BF2n5PPvag4CzuEKcfzyQKhRatZCZBL4brLq7BpcGZBMOQuyEOYiThdGIf8zmwqu1zuxRyYNJgf24RVG54hsaaqs4EJKV7QDFrxVoaAc4QUaHGzz0ZBZAeodXRJLVoHijeKRWPWK8PLqVWEmmaT80olaWfZBgXYJpwJK1kZD"

print("🔍 Test du token Facebook...")
print(f"Token: {TOKEN[:30]}...")

# Test 1: Vérifier le token
url = f"https://graph.facebook.com/v18.0/me?access_token={TOKEN}"
print(f"\n📡 Appel API: {url[:60]}...")

try:
    response = requests.get(url, timeout=10)
    data = response.json()
    print(f"\n📥 Réponse: {data}")
    
    if 'error' in data:
        print(f"\n❌ ERREUR: {data['error']['message']}")
    else:
        print(f"\n✅ Token valide!")
        print(f"   ID: {data.get('id')}")
        print(f"   Nom: {data.get('name')}")
        
        # Test 2: Lister les pages
        print("\n📄 Récupération des pages...")
        pages_url = f"https://graph.facebook.com/v18.0/me/accounts?access_token={TOKEN}"
        pages_response = requests.get(pages_url, timeout=10)
        pages_data = pages_response.json()
        
        if 'data' in pages_data:
            print(f"   ✅ {len(pages_data['data'])} page(s) trouvée(s):")
            for page in pages_data['data']:
                print(f"      - {page.get('name')} (ID: {page.get('id')})")
        else:
            print(f"   ⚠️ Aucune page ou erreur: {pages_data}")
            
except Exception as e:
    print(f"\n❌ Erreur: {e}")
