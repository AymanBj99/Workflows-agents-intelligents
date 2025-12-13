"""
Test du nouveau token et liste des pages
"""
import requests

TOKEN = "EAA64ZCtllvCQBQAzLB4HhVYNbPlURie3JH67wtgUhxZAIhqtjJ9ziaB6tkiJDXRcupTOfjjb1cQBg1W6UOJQDNrDvkvuyPI0uQhDKKDGyMeKF9bOTyWjD1zFnfTIhM9KRcQ89hSdrZCiBqRwXqUSW8EPvRuA6pP0Sb69vZCtgp5pNGmFg5Fhr0hvShTEPphUtMmiTqgW9euZBy8ZAZAfKt5NDJotsUUakuyZCvXPO2AZD"

print("🔍 Test du token...")
print(f"Token: {TOKEN[:30]}...\n")

# 1. Test identité
print("=" * 50)
print("📌 ÉTAPE 1: Vérification de l'identité")
print("=" * 50)
url = f"https://graph.facebook.com/v18.0/me?access_token={TOKEN}"
response = requests.get(url, timeout=10)
data = response.json()
print(f"Réponse: {data}\n")

if 'error' in data:
    print(f"❌ Erreur: {data['error']['message']}")
else:
    print(f"✅ Token valide! ID: {data.get('id')}, Nom: {data.get('name')}")

# 2. Liste des pages
print("\n" + "=" * 50)
print("📌 ÉTAPE 2: Liste des pages Facebook")
print("=" * 50)
pages_url = f"https://graph.facebook.com/v18.0/me/accounts?access_token={TOKEN}"
response = requests.get(pages_url, timeout=10)
pages_data = response.json()
print(f"Réponse: {pages_data}\n")

if 'data' in pages_data and pages_data['data']:
    print(f"✅ {len(pages_data['data'])} page(s) trouvée(s):")
    for page in pages_data['data']:
        print(f"\n   📄 Page: {page.get('name')}")
        print(f"      ID: {page.get('id')}")
        print(f"      Token: {page.get('access_token', 'N/A')[:30]}...")
        
        # 3. Récupérer les posts de cette page
        page_id = page.get('id')
        page_token = page.get('access_token')
        
        if page_token:
            print(f"\n   📝 Récupération des posts...")
            posts_url = f"https://graph.facebook.com/v18.0/{page_id}/posts?access_token={page_token}&fields=message,comments{{message,from}}&limit=5"
            posts_response = requests.get(posts_url, timeout=10)
            posts_data = posts_response.json()
            
            if 'data' in posts_data:
                print(f"   ✅ {len(posts_data['data'])} post(s) trouvé(s)")
                for i, post in enumerate(posts_data['data'][:3], 1):
                    msg = post.get('message', 'Pas de texte')[:50]
                    print(f"      {i}. {msg}...")
                    
                    # Commentaires
                    comments = post.get('comments', {}).get('data', [])
                    if comments:
                        print(f"         💬 {len(comments)} commentaire(s)")
            else:
                print(f"   ⚠️ Erreur posts: {posts_data.get('error', {}).get('message', posts_data)}")
else:
    print("⚠️ Aucune page trouvée ou erreur")
    if 'error' in pages_data:
        print(f"Erreur: {pages_data['error']['message']}")
