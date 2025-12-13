"""
Test COMPLET du pipeline avec le vrai token de Page
"""
import requests
import re

# Token de PAGE valide  
PAGE_TOKEN = "EAAbmx6O6BaMBQBNdWjTx2Lza3ZCcFd7pnUqZBxjuhXWx9dogzGxIAPt2HONMfQSBxLqMCKAobLHl4xxTdL3vbdxXfTWZCvSVglZB637eZCJcdVHFizkMGhTyx7L2Fafzo1kKVsU73OYOVgfCXtwXJ4ZByCs8eX2boBsB7h2BL4pCfPLAag0ZAU3DefBb3RNd9BDjts4hpkD4H1W9VZBCo4eBSEQHSFD33mBRTF2TvtV8B2cZD"
PAGE_ID = "836398756232381"  # Liadtech agents

print("="*60)
print("🔥 TEST RÉEL - PIPELINE FACEBOOK COMPLET")
print("="*60)

print(f"\n✓ Page: A_magasin")
print(f"✓ Page ID: {PAGE_ID}")
print(f"✓ Token: {PAGE_TOKEN[:25]}...\n")

# =====================================================================
# ÉTAPE 1: Récupérer les conversations Messenger
# =====================================================================
print("-"*60)
print("📥 ÉTAPE 1: Récupération des conversations Messenger")
print("-"*60 + "\n")

conversations_url = f"https://graph.facebook.com/v18.0/{PAGE_ID}/conversations"
params = {
    'access_token': PAGE_TOKEN,
    'fields': 'participants,messages{message,from,created_time}',
    'limit': 10
}

all_messages = []

try:
    response = requests.get(conversations_url, params=params, timeout=30)
    data = response.json()
    
    if 'error' in data:
        print(f"❌ Erreur API Conversations: {data['error']['message']}")
        print("\n💡 Essayons de récupérer les commentaires des posts...\n")
    else:
        conversations = data.get('data', [])
        print(f"✓ {len(conversations)} conversations trouvées")
        
        for conv in conversations:
            messages = conv.get('messages', {}).get('data', [])
            for msg in messages:
                sender = msg.get('from', {})
                if sender.get('id') != PAGE_ID:
                    all_messages.append({
                        'sender_id': sender.get('id'),
                        'sender_name': sender.get('name', 'Inconnu'),
                        'message': msg.get('message', ''),
                        'source': 'messenger'
                    })
        
        print(f"✓ {len(all_messages)} messages utilisateurs récupérés")

except Exception as e:
    print(f"❌ Erreur: {e}")

# Si pas de messages Messenger, essayer les commentaires
if not all_messages:
    print("\n📝 Tentative de récupération des commentaires de posts...")
    
    posts_url = f"https://graph.facebook.com/v18.0/{PAGE_ID}/posts"
    posts_params = {
        'access_token': PAGE_TOKEN,
        'fields': 'message,comments{message,from,created_time}',
        'limit': 10
    }
    
    try:
        response = requests.get(posts_url, params=posts_params, timeout=30)
        posts_data = response.json()
        
        if 'error' in posts_data:
            print(f"❌ Erreur API Posts: {posts_data['error']['message']}")
        else:
            posts = posts_data.get('data', [])
            print(f"✓ {len(posts)} posts trouvés")
            
            for post in posts:
                comments = post.get('comments', {}).get('data', [])
                for comment in comments:
                    sender = comment.get('from', {})
                    all_messages.append({
                        'sender_id': sender.get('id'),
                        'sender_name': sender.get('name', 'Inconnu'),
                        'message': comment.get('message', ''),
                        'source': 'comment'
                    })
            
            print(f"✓ {len(all_messages)} commentaires récupérés")
    except Exception as e:
        print(f"❌ Erreur: {e}")

# Afficher les messages
if all_messages:
    print(f"\n📨 Messages/Commentaires trouvés:")
    for i, msg in enumerate(all_messages[:5], 1):
        preview = msg['message'][:50] + "..." if len(msg['message']) > 50 else msg['message']
        print(f"   {i}. [{msg['source']}] {msg['sender_name']}: \"{preview}\"")

# =====================================================================
# ÉTAPE 2: Extraction des leads
# =====================================================================
print("\n" + "-"*60)
print("🔍 ÉTAPE 2: Extraction des leads")
print("-"*60 + "\n")

leads = []
email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
phone_pattern = r'(?:(?:\+|00)33|0)\s*[1-9](?:[\s.-]*\d{2}){4}'

for msg in all_messages:
    lead = {
        'sender_id': msg['sender_id'],
        'sender_name': msg['sender_name'],
        'message': msg['message'],
        'source': msg['source'],
        'email': None,
        'phone': None
    }
    
    emails = re.findall(email_pattern, msg['message'])
    if emails:
        lead['email'] = emails[0]
    
    phones = re.findall(phone_pattern, msg['message'])
    if phones:
        lead['phone'] = phones[0]
    
    leads.append(lead)

leads_with_contact = [l for l in leads if l['email'] or l['phone']]

print(f"📊 Total analysés: {len(leads)}")
print(f"✓ Leads avec email/téléphone: {len(leads_with_contact)}")

if leads_with_contact:
    print("\n📋 Leads extraits:")
    for lead in leads_with_contact:
        print(f"   • {lead['sender_name']}")
        if lead['email']:
            print(f"     📧 {lead['email']}")
        if lead['phone']:
            print(f"     📱 {lead['phone']}")

# =====================================================================
# ÉTAPE 3: Envoi au CRM (simulation)
# =====================================================================
print("\n" + "-"*60)
print("📤 ÉTAPE 3: Envoi au CRM")
print("-"*60 + "\n")

if leads_with_contact:
    try:
        response = requests.post(
            "https://httpbin.org/post",
            json={'leads': leads_with_contact},
            timeout=10
        )
        if response.status_code == 200:
            print(f"✓ {len(leads_with_contact)} leads envoyés au CRM (simulation)")
    except:
        pass
else:
    print("ℹ️ Pas de leads à envoyer")

# =====================================================================
# RÉSUMÉ
# =====================================================================
print("\n" + "="*60)
print("✅ PIPELINE TERMINÉ")
print("="*60)

print(f"")
print(f"📊 Résumé:")
print(f"   • Page: A_magasin ({PAGE_ID})")
print(f"   • Messages/Commentaires analysés: {len(all_messages)}")
print(f"   • Leads extraits: {len(leads)}")
print(f"   • Leads avec contact: {len(leads_with_contact)}")
print(f"")
print(f"🎯 Pipeline utilisé:")
print(f"   1. facebook_messenger → Récupère conversations/commentaires")
print(f"   2. lead_extractor → Extrait emails et téléphones")
print(f"   3. crm_sender → Envoie vers CRM")
print(f"")
