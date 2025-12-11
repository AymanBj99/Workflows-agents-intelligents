# facebook_agent/agents.py
from PIL import Image
import requests
import io
import time
from datetime import datetime, timedelta
import json
import openai
from django.conf import settings
from .models import FacebookComment, ResponseTemplate, MessengerMessage, BusinessInfo
import os
openai.api_key = settings.OPENAI_API_KEY

class AgentFacebookHelper:
    def __init__(self, language='fr', page=None):
        # Configuration depuis settings.py
        self.fb_access_token = settings.FB_ACCESS_TOKEN
        self.fb_page_id = settings.FB_PAGE_ID
        self.OPENAI_KEY = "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"
        self.graph_api_base = f"https://graph.facebook.com/{settings.FB_API_VERSION}"
        self.openai_client = openai.Client(api_key=self.OPENAI_KEY)
        self.language = language

        self.page = page

         # Configuration pour la génération d'images
        self.HF_API_TOKEN = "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"
        self.HF_MODEL_ID = "stabilityai/stable-diffusion-xl-base-1.0"
        self.HF_API_URL = f"https://api-inference.huggingface.co/models/{self.HF_MODEL_ID}"
        self.HF_HEADERS = {"Authorization": f"Bearer {self.HF_API_TOKEN}"}
        
        # Le chemin où sauvegarder les images générées
        self.GENERATED_IMAGES_DIR = os.path.join(settings.BASE_DIR, 'static', 'generated_images')
        if not os.path.exists(self.GENERATED_IMAGES_DIR):
            os.makedirs(self.GENERATED_IMAGES_DIR)

    def get_prompts(self):
        prompts = {
            'fr': {
                'analyze_comment': "Analyse ce commentaire Facebook selon ces critères :\nCommentaire : \"{text}\"\nRéponds STRICTEMENT au format JSON :{{\n\"sentiment\": \"positive|neutral|negative\",\n\"intent\": \"question|appointment|purchase|feedback|other\",\n\"urgency\": \"high|medium|low\"\n}}",
                'ai_reply': "**Contexte de l'entreprise :**\n{business_context}\n\n**Tâche :**\nTu es un assistant IA serviable, amical et professionnel représentant la page Facebook.\nRéponds au message de l'utilisateur nommé '{username}' dans la même langue que son message.\nLa réponse doit être concise (2-3 phrases), polie et pertinente par rapport à son message et au contexte de l'entreprise.\n\n**Message de l'utilisateur :**\n\"{message_text}\"\n",
                'post_idea': "Basé sur les informations suivantes sur l'entreprise/service :\n\"{user_info}\"\n\nGénère une idée de post concise et percutante pour les réseaux sociaux. L'idée doit être une courte phrase ou un titre, sans hashtags ni emojis. Évite de générer du contenu identique à cette idée précédente (si fournie) : \"{previous_idea}\".\nRetourne uniquement le titre du post, sans texte supplémentaire ni conversation.",
                'post_content': "À partir de cette idée de post : \"{idea_text}\"\nGénère le texte complet d'un post percutant et créatif pour les réseaux sociaux. Le post doit être professionnel, et inclure des emojis pertinents, et des tags.\nRetourne uniquement le texte du post, sans préface ni autre explication.",
                'image_prompt': "À partir de cette idée de post : \"{idea_text}\".\nGénère un prompt descriptif pour un modèle de génération d'images. Le prompt doit être en anglais, et visuellement évocateur.\nExemple: A dog wearing a business suit in a meeting room, photorealistic.\nRetourne uniquement le prompt."
            },
            'en': {
                'analyze_comment': "Analyze this Facebook comment based on these criteria:\nComment: \"{text}\"\nReply STRICTLY in JSON format:{{\n\"sentiment\": \"positive|neutral|negative\",\n\"intent\": \"question|appointment|purchase|feedback|other\",\n\"urgency\": \"high|medium|low\"\n}}",
                'ai_reply': "**Company Context:**\n{business_context}\n\n**Task:**\nYou are a helpful, friendly, and professional AI assistant representing the Facebook page.\nReply to the message from the user named '{username}' in the same language as their message.\nThe response should be concise (2-3 sentences), polite, and relevant to their message and the company context.\n\n**User's message:**\n\"{message_text}\"\n",
                'post_idea': "Based on the following information about the company/service:\n\"{user_info}\"\n\nGenerate a creative and engaging social media post idea. The idea should be a short, punchy title, without hashtags or emojis. Avoid generating content identical to this previous idea (if provided): \"{previous_idea}\".\nReturn only the post title, without any extra text or conversation.",
                'post_content': "From this post idea: \"{idea_text}\"\nGenerate the full text for an impactful and creative social media post. The post should be professional, include relevant emojis and tags.\nReturn only the post text, without any preface or other explanation.",
                'image_prompt': "From this post idea: \"{idea_text}\".\nGenerate a descriptive prompt for an image generation model. The prompt must be in English, and visually evocative.\nExample: A dog wearing a business suit in a meeting room, photorealistic.\nReturn only the prompt."
            }
        }
        return prompts.get(self.language, prompts['fr'])

    def poster(self, post_text, image_url=None, cta_url=None):
        # Ensure post_text is a string
        if post_text is None:
            post_text = ""

        if cta_url:
            post_text += f"\n\nDécouvrez plus ici : {cta_url}"

        url = f"{self.graph_api_base}/{self.fb_page_id}/photos"
        payload = {
            'message': post_text,
            'access_token': self.fb_access_token
        }
        files = {}

        if image_url:
            try:
                with open(image_url, 'rb') as f:
                    files['source'] = f
                    response = requests.post(url, data=payload, files=files)
            except FileNotFoundError:
                print(f"❌ Erreur : Fichier image non trouvé à l'emplacement {image_url}")
                return False
        else:
            url = f"{self.graph_api_base}/{self.fb_page_id}/feed"
            response = requests.post(url, data=payload)

        try:
            response.raise_for_status()
            print(f"✅ Post publié avec succès ! ID du post : {response.json().get('id')}")
            return True
        except requests.exceptions.RequestException as e:
            print(f"❌ Échec de la publication du post: {e}")
            print(f"Réponse de l'API : {response.text}")
            return False
    
    def send_inbox_reply(self, user_id, message_text):
        """Envoie une réponse à un message Messenger."""
        url = f"{self.graph_api_base}/me/messages"
        payload = {
            "recipient": {"id": user_id},
            "message": {"text": message_text},
            "messaging_type": "RESPONSE",
            "access_token": self.fb_access_token
        }
        try:
            response = requests.post(url, json=payload)
            if response.status_code == 200:
                print(f"✅ Réponse envoyée à l'utilisateur {user_id}")
                return True
            else:
                print(f"❌ Échec réponse utilisateur {user_id}: {response.text}")
                return False
        except Exception as e:
            print(f"Erreur envoi message privé: {e}")
            return False

    def send_reply(self, comment_id, reply):
        """Envoie une réponse à un commentaire Facebook."""
        url = f"{self.graph_api_base}/{comment_id}/comments"
        payload = {
            'message': reply,
            'access_token': self.fb_access_token
        }
        try:
            r = requests.post(url, data=payload)
            return r.status_code == 200
        except Exception as e:
            print(f"Erreur envoi Facebook: {e}")
            return False

    def analyze_comment(self, text):
        """Analyse un texte avec l'IA d'OpenAI."""
        prompts = self.get_prompts()
        prompt = prompts['analyze_comment'].format(text=text)
        try:
            response = self.openai_client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                response_format={ "type": "json_object" }
            )
            result = json.loads(response.choices[0].message.content)
            return {
                "sentiment": result.get('sentiment', 'neutral'),
                "intent": result.get('intent', 'other'),
                "urgency": result.get('urgency', 'low')
            }
        except Exception as e:
            print(f"Erreur analyse GPT: {e}")
            return {"sentiment": "neutral", "intent": "other", "urgency": "low"}

    def get_cta_url(self, intent):
        """Retourner le cta url à partir d'un template de la base de données."""
        try:
            # Filter by page if available
            if self.page:
                tpl = ResponseTemplate.objects.filter(
                    page=self.page, 
                    category=intent, 
                    active=True
                ).first()
            else:
                tpl = ResponseTemplate.objects.filter(
                    category=intent, 
                    active=True
                ).first()
            
            if tpl:
                return tpl.cta_url
        except ResponseTemplate.DoesNotExist:
            return None
        return None

    def fetch_all_comments(self):
        """Retrieves all historical comments and stores them in the database."""
        posts_url = f"{self.graph_api_base}/{self.fb_page_id}/feed"
        
        try:
            posts_response = requests.get(posts_url, params={
                'access_token': self.fb_access_token, 
                'fields': 'id,created_time', 
                'limit': 100
            })
            posts = posts_response.json().get('data', [])
            
            for post in posts:
                post_id = post['id']
                comments_url = f"{self.graph_api_base}/{post_id}/comments"
                comments_response = requests.get(comments_url, params={
                    'access_token': self.fb_access_token, 
                    'fields': 'id,message,from{name},created_time', 
                    'limit': 100
                })
                comments = comments_response.json().get('data', [])
                
                for comment in comments:
                    if not FacebookComment.objects.filter(comment_id=comment['id']).exists():
                        author_name = comment.get('from', {}).get('name', 'Anonyme')
                        message = comment.get('message', '')
                        published_at = datetime.strptime(comment['created_time'], '%Y-%m-%dT%H:%M:%S+0000')
                        
                        # ADD PAGE REFERENCE
                        FacebookComment.objects.create(
                            page=self.page,  # NEW
                            comment_id=comment['id'],
                            post_id=post_id,
                            message=message,
                            author_name=author_name,
                            published_at=published_at,
                            processed=False,
                            responded=False
                        )
        except Exception as e:
            print(f"Erreur récupération historique: {e}")

    def reply_on_unanswered_comments(self):
        """
        Trouve les commentaires analysés mais non répondus et y répond.
        """
        unanswered_comments = FacebookComment.objects.filter(processed=True, responded=False).order_by('published_at')
        
        for comment in unanswered_comments:
            try:
                cta_url = self.get_cta_url(comment.intent)
                reply = self.generate_ai_reply(comment.message, comment.author_name, cta_url)
                
                response_sent = False
                response_text = None
                
                if reply:
                    response_sent = self.send_reply(comment.comment_id, reply)
                    response_text = reply if response_sent else None
                
                comment.responded = response_sent
                comment.response_text = response_text
                comment.save()
                
                print(f"Commentaire de {comment.author_name} a reçu une réponse : {response_sent}")

            except Exception as e:
                print(f"Erreur lors de la réponse au commentaire {comment.id}: {e}")


    def generate_ai_reply(self, message_text, username, cta_url=None):
        """
        Génère une réponse IA naturelle et contextuelle pour un message donné.
        """
        try:
            prompts = self.get_prompts()
            business_info = BusinessInfo.objects.first()
            business_context = business_info.description if business_info else "Vous êtes un assistant virtuel pour une page Facebook."
            
            prompt = prompts['ai_reply'].format(business_context=business_context, username=username, message_text=message_text)
            
            response = self.openai_client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7
            )

            ai_reply = response.choices[0].message.content.strip()
            
            # Ajoute le CTA si pertinent
            if cta_url and cta_url != 'N/A':
                ai_reply += f"\n\nPour en savoir plus, n'hésitez pas à visiter notre lien : {cta_url}"

            return ai_reply

        except Exception as e:
            print(f"Erreur génération réponse IA: {e}")
            return "Nous avons bien reçu votre message et nous vous répondrons dès que possible."
        
    def process_comments(self):
        """Traite les commentaires non analysés et répond si nécessaire."""
        # Filter by page
        if self.page:
            unprocessed_comments = FacebookComment.objects.filter(
                page=self.page,
                processed=False
            ).order_by('published_at')
        else:
            unprocessed_comments = FacebookComment.objects.filter(
                processed=False
            ).order_by('published_at')
        
        for comment in unprocessed_comments:
            try:
                analysis = self.analyze_comment(comment.message)
                
                comment.sentiment = analysis['sentiment']
                comment.intent = analysis['intent']
                comment.urgency = analysis['urgency']
                
                cta_url = self.get_cta_url(comment.intent)
                reply = self.generate_ai_reply(comment.message, comment.author_name, cta_url)

                response_sent = False
                if reply:
                    response_sent = self.send_reply(comment.comment_id, reply)

                comment.response_text = reply if response_sent else None
                comment.responded = response_sent
                comment.processed = True
                comment.save()

                if response_sent:
                    print(f"Commentaire FB ID : {comment.comment_id} traité et réponse envoyée.")
                else:
                    print(f"Commentaire FB ID : {comment.comment_id} traité mais aucune réponse envoyée.")

            except Exception as e:
                print(f"Erreur traitement commentaire FB ID {getattr(comment, 'comment_id', comment.id)}: {e}")
                comment.processed = True
                comment.save()

    def fetch_recent_comments(self):
        """
        Récupère les commentaires récents (via un intervalle de temps) 
        et les stocke dans la base de données.
        """
        now = datetime.utcnow()
        one_minute_ago = now - timedelta(minutes=1)
        since_timestamp = int(time.mktime(one_minute_ago.timetuple()))
        
        posts_url = f"{self.graph_api_base}/{self.fb_page_id}/posts"
        posts_params = {
            'access_token': self.fb_access_token,
            'fields': 'id,created_time',
            'since': since_timestamp,
        }
        
        print(f"[{datetime.now()}] Début de la récupération des commentaires récents...")
        
        try:
            posts_response = requests.get(posts_url, params=posts_params)
            posts_response.raise_for_status()
            posts = posts_response.json().get('data', [])
            
            if not posts:
                print("-> Aucun nouveau post trouvé dans l'intervalle de temps.")
                return

            for post in posts:
                post_id = post['id']
                comments_url = f"{self.graph_api_base}/{post_id}/comments"
                comments_params = {
                    'access_token': self.fb_access_token,
                    'fields': 'id,message,from{name},created_time',
                    'limit': 50,
                    'since': since_timestamp,
                }
                
                comments_response = requests.get(comments_url, params=comments_params)
                comments_response.raise_for_status()
                comments = comments_response.json().get('data', [])
                
                if not comments:
                    print(f"-> Aucun nouveau commentaire trouvé pour le post {post_id}.")
                    continue
                
                for comment in comments:
                    comment_id = comment['id']
                    if not FacebookComment.objects.filter(comment_id=comment_id).exists():
                        author_name = comment.get('from', {}).get('name', 'Unknown')
                        message = comment.get('message', '')
                        published_at_str = comment['created_time']
                        published_at = datetime.strptime(published_at_str, '%Y-%m-%dT%H:%M:%S+0000')
                        
                        FacebookComment.objects.create(
                            page=self.page,  # NEW
                            comment_id=comment_id,
                            post_id=post_id,
                            message=message,
                            author_name=author_name,
                            published_at=published_at,
                            processed=False,
                            responded=False
                        )
                        print(f"-> Nouveau commentaire de {author_name} ajouté.")
        
        except requests.exceptions.RequestException as e:
            print(f"[{datetime.now()}] Erreur lors de l'appel à l'API Facebook : {e}")
        except Exception as e:
            print(f"[{datetime.now()}] Erreur inattendue : {e}")
        
        print(f"[{datetime.now()}] Récupération des commentaires récents terminée.")
    
    def generate_post_idea(self, user_info, post_number, post_day, previous_idea=None):
        """
        Generates a post idea (title) based on user info, day, and post number.
        """
        prompts = self.get_prompts()
        prompt = prompts['post_idea'].format(
            user_info=user_info,
            post_day=post_day,
            post_number=post_number,
            previous_idea=previous_idea
        )
        try:
            response = self.openai_client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.8
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"Erreur lors de la génération de l'idée de post par l'IA : {e}")
            return "Une idée de post générique."
        
    def generate_post_content(self, idea_text):
        """
        Generates the full post content based on the post idea.
        """
        prompts = self.get_prompts()
        prompt = prompts['post_content'].format(idea_text=idea_text)
        try:
            response = self.openai_client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.8
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"Erreur lors de la génération du contenu de post par l'IA : {e}")
            return idea_text
        
    def get_page_conversations(self, conversation_id=None):
        """
        Récupère les conversations récentes de la page.
        """
        url = f"{self.graph_api_base}/{self.fb_page_id}/conversations"
        params = {
            'access_token': self.fb_access_token,
            'fields': 'id,updated_time,participants,messages.limit(1){message,from,created_time}'
        }
        try:
            response = requests.get(url, params=params)
            response.raise_for_status()
            return response.json().get('data', [])
        except requests.exceptions.RequestException as e:
            print(f"Erreur lors de la récupération des conversations: {e}")
            return []

    def get_all_messages(self, conversation_id):
        """
        Récupère tous les messages d'une conversation spécifique.
        """
        url = f"{self.graph_api_base}/{conversation_id}/messages"
        params = {
            'access_token': self.fb_access_token,
            'fields': 'from,message,created_time',
            'limit': 100
        }
        messages = []
        while url:
            try:
                response = requests.get(url, params=params)
                response.raise_for_status()
                data = response.json()
                messages.extend(data.get('data', []))
                url = data.get('paging', {}).get('next')
                params = {}
            except requests.exceptions.RequestException as e:
                print(f"Erreur lors de la récupération des messages : {e}")
                return []
        messages.sort(key=lambda x: datetime.strptime(x['created_time'], '%Y-%m-%dT%H:%M:%S+0000'))
        return messages

    def process_inbox_conversations(self):
        """Récupère, traite et répond aux nouveaux messages privés."""
        conversations = self.get_page_conversations()
        page_participants = {self.fb_page_id}
        
        for conv in conversations:
            messages_data = conv.get('messages', {}).get('data', [])
            if not messages_data:
                continue

            last_msg = messages_data[0]
            last_sender_id = last_msg['from']['id']
            last_text = last_msg.get('message', '').strip()
            
            if last_sender_id in page_participants:
                print(f"Dernier message de la conversation {conv['id']} vient de nous. Ignoré.")
                continue

            # Check if message already processed (filter by page)
            if self.page:
                already_exists = MessengerMessage.objects.filter(
                    page=self.page,
                    message=last_text, 
                    sender_id=last_sender_id
                ).exists()
            else:
                already_exists = MessengerMessage.objects.filter(
                    message=last_text, 
                    sender_id=last_sender_id
                ).exists()
            
            if already_exists:
                print(f"Message de {last_sender_id} déjà traité. Ignoré.")
                continue

            if last_text:
                analysis = self.analyze_comment(last_text)
                cta_url = self.get_cta_url(analysis['intent'])
                reply_text = self.generate_ai_reply(last_text, last_msg['from']['name'], cta_url)
                
                response_sent = False
                
                if reply_text:
                    response_sent = self.send_inbox_reply(last_sender_id, reply_text)
                
                # ADD PAGE REFERENCE
                MessengerMessage.objects.create(
                    page=self.page,  # NEW
                    sender_id=last_sender_id,
                    sender_name=last_msg['from']['name'],
                    message=last_text,
                    created_at=datetime.strptime(last_msg['created_time'], '%Y-%m-%dT%H:%M:%S+0000'),
                    sentiment=analysis['sentiment'],
                    intent=analysis['intent'],
                    urgency=analysis['urgency'],
                    response_text=reply_text if response_sent else None,
                    responded=response_sent
                )
                print(f"Message de {last_sender_id} traité et sauvegardé.")

            time.sleep(1)

            time.sleep(1)
    def analyze_and_reply(self, message_text, username):
        """
        Analyse le message (sentiment, intent, urgence) et génère
        une réponse IA adaptée, le tout en un seul appel OpenAI.
        """
        try:
            prompts = self.get_prompts()
            prompt = prompts['analyze_comment'].format(text=message_text)
            
            response = self.openai_client.chat.completions.create(
                model=settings.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                temperature=0.5
            )

            content = response.choices[0].message.content.strip()

            import json
            try:
                result = json.loads(content)
            except json.JSONDecodeError:
                result = {
                    "sentiment": "neutral",
                    "intent": "unknown",
                    "urgency": "low",
                    "reply": content
                }

            return result

        except Exception as e:
            print(f"Erreur analyse/réponse IA: {e}")
            return None

    def generate_image_from_idea(self, idea_text):
        """
        Génère une image à partir d'un texte d'idée de post et la sauvegarde localement.
        Retourne le chemin d'accès local de l'image.
        """
        prompts = self.get_prompts()
        image_prompt = prompts['image_prompt'].format(idea_text=idea_text)
        
        print(f"Querying the model with prompt: '{image_prompt}'...")
        
        payload = {"inputs": image_prompt}
        
        try:
            response = requests.post(self.HF_API_URL, headers=self.HF_HEADERS, json=payload)
            response.raise_for_status() # Lève une exception pour les codes d'état d'erreur
            
            # The API returns the image data directly
            image_bytes = response.content
            
            # Create a safe filename from the prompt
            safe_filename = "".join([c for c in image_prompt if c.isalnum() or c in " .-_"]).rstrip()
            filename = f"{safe_filename[:50]}.png"
            output_path = os.path.join(self.GENERATED_IMAGES_DIR, filename)

            # Open and save the image
            image = Image.open(io.BytesIO(image_bytes))
            image.save(output_path)
            print(f"Image successfully saved to: {output_path}")
            
            # Retourne le chemin relatif pour la base de données
            relative_path = os.path.join('generated_images', filename).replace('\\', '/')
            return relative_path
            
        except requests.exceptions.RequestException as e:
            print(f"Error calling Hugging Face API: {e}")
            print(f"API response: {response.text}")
            return None
        except Exception as e:
            print(f"Could not process or save the image. Error: {e}")
            return None
        

    # def process_new_comments_and_reply(self):
    #     """
    #     Récupère les commentaires récents, les analyse et y répond en une seule étape.
    #     """
    #     print("Début du traitement des nouveaux commentaires...")
    #     # Use a small time window to avoid processing duplicates
    #     now = datetime.utcnow()
    #     one_minute_ago = now - timedelta(minutes=90)
        
    #     # Fetch recent posts and their comments
    #     posts_url = f"{self.graph_api_base}/{self.fb_page_id}/posts"
    #     posts_params = {
    #         'access_token': self.fb_access_token,
    #         'fields': 'id,created_time',
    #         'since': int(one_minute_ago.timestamp()),
    #     }
        
    #     try:
    #         posts_response = requests.get(posts_url, params=posts_params)
    #         posts_response.raise_for_status()
    #         posts = posts_response.json().get('data', [])

    #         for post in posts:
    #             post_id = post['id']
    #             comments_url = f"{self.graph_api_base}/{post_id}/comments"
    #             comments_params = {
    #                 'access_token': self.fb_access_token,
    #                 'fields': 'id,message,from{name},created_time',
    #                 'limit': 50,
    #                 'since': int(one_minute_ago.timestamp()),
    #             }
                
    #             comments_response = requests.get(comments_url, params=comments_params)
    #             comments_response.raise_for_status()
    #             comments = comments_response.json().get('data', [])
                
    #             for comment in comments:
    #                 comment_id = comment['id']
    #                 # Check if the comment is already in the database
    #                 if not FacebookComment.objects.filter(comment_id=comment_id).exists():
    #                     author_name = comment.get('from', {}).get('name', 'Anonyme')
    #                     message_text = comment.get('message', '')
    #                     published_at = datetime.strptime(comment['created_time'], '%Y-%m-%dT%H:%M:%S+0000')
                        
    #                     # Analyze the comment and get a reply in one call
    #                     analysis = self.analyze_comment(message_text)
                        
    #                     # Generate a reply based on the analysis
    #                     cta_url = self.get_cta_url(analysis['intent'])
    #                     reply_text = self.generate_ai_reply(message_text, author_name, cta_url)
                        
    #                     response_sent = False
    #                     if reply_text:
    #                         response_sent = self.send_reply(comment_id, reply_text)
                        
    #                     # Create and save the new comment object with all its data
    #                     FacebookComment.objects.create(
    #                         comment_id=comment_id,
    #                         post_id=post_id,
    #                         message=message_text,
    #                         author_name=author_name,
    #                         published_at=published_at,
    #                         sentiment=analysis['sentiment'],
    #                         intent=analysis['intent'],
    #                         urgency=analysis['urgency'],
    #                         responded=response_sent,
    #                         response_text=reply_text if response_sent else None,
    #                         processed=True
    #                     )
    #                     print(f"-> New comment from {author_name} processed and replied to.")
    #         print("Traitement des nouveaux commentaires terminé.")
    #     except requests.exceptions.RequestException as e:
    #         print(f"Error calling Facebook API: {e}")
    #     except Exception as e:
    #         print(f"Unexpected error: {e}")

    def process_new_comments_and_reply(self):
        """Récupère les commentaires récents, les analyse et y répond en une seule étape."""
        print("--- Début du traitement des nouveaux commentaires (process_new_comments_and_reply) ---")
        
        now = datetime.utcnow()
        five_minutes_ago = now - timedelta(minutes=120)
        since_timestamp = int(five_minutes_ago.timestamp())
        
        print(f"--> Time window start (UTC): {five_minutes_ago.strftime('%Y-%m-%d %H:%M:%S')} (Timestamp: {since_timestamp})")
        
        posts_url = f"{self.graph_api_base}/{self.fb_page_id}/posts"
        posts_params = {
            'access_token': self.fb_access_token,
            'fields': 'id,created_time',
            'limit': 10,
        }
        
        try:
            posts_response = requests.get(posts_url, params=posts_params)
            posts_response.raise_for_status()
            posts = posts_response.json().get('data', [])

            if not posts:
                print("!!! VERIFICATION: No NEW posts fetched within the limit. Skipping comment check. !!!")
            else:
                print(f"--- VERIFICATION: {len(posts)} NEW posts found. Starting comment check. ---")

            for post in posts:
                post_id = post.get('id')
                post_created_time = post.get('created_time')
                if not post_id:
                    print("Skipping malformed post object.")
                    continue

                print(f"Checking comments for Post ID: {post_id} (Created: {post_created_time})")

                comments_url = f"{self.graph_api_base}/{post_id}/comments"
                comments_params = {
                    'access_token': self.fb_access_token,
                    'fields': 'id,message,from{name},created_time',
                    'limit': 50,
                    'since': since_timestamp,
                }
                
                comments_response = requests.get(comments_url, params=comments_params)
                comments_response.raise_for_status()
                comments = comments_response.json().get('data', [])
                
                if not comments:
                    print(f"-> No new comments found on post {post_id} within the time window.")
                    continue
                else:
                    print(f"-> Found {len(comments)} potential new comments on post {post_id}. Filtering against DB...")

                for comment in comments:
                    try:
                        comment_id = comment['id']
                        
                        # Check if comment exists (filter by page)
                        if self.page:
                            comment_exists = FacebookComment.objects.filter(
                                page=self.page,
                                comment_id=comment_id
                            ).exists()
                        else:
                            comment_exists = FacebookComment.objects.filter(
                                comment_id=comment_id
                            ).exists()
                        
                        if not comment_exists:
                            author_name = comment.get('from', {}).get('name', 'Anonyme')
                            message_text = comment.get('message', '')
                            published_at = datetime.strptime(comment['created_time'], '%Y-%m-%dT%H:%M:%S+0000')
                            
                            print(f"!!! NEW COMMENT FOUND: ID {comment_id} from {author_name}. Processing... !!!")
                            
                            analysis = self.analyze_comment(message_text)
                            cta_url = self.get_cta_url(analysis['intent'])
                            reply_text = self.generate_ai_reply(message_text, author_name, cta_url)
                            
                            response_sent = False
                            if reply_text:
                                response_sent = self.send_reply(comment_id, reply_text)
                            
                            # ADD PAGE REFERENCE
                            FacebookComment.objects.create(
                                page=self.page,  # NEW
                                comment_id=comment_id,
                                post_id=post_id,
                                message=message_text,
                                author_name=author_name,
                                published_at=published_at,
                                sentiment=analysis['sentiment'],
                                intent=analysis['intent'],
                                urgency=analysis['urgency'],
                                responded=response_sent,
                                response_text=reply_text if response_sent else None,
                                processed=True
                            )
                            print(f"-> New comment from {author_name} processed and replied to.")
                        else:
                            print(f"-> Comment {comment_id} already exists in DB. Skipping.")

                    except KeyError as e:
                        print(f"!!! CRITICAL ERROR: Malformed comment data on post {post_id}. Missing key: {e}. Skipping comment.")
                    except Exception as e:
                        print(f"!!! CRITICAL ERROR: Unexpected error while processing comment on post {post_id}: {e}. Skipping comment.")

            print("--- Traitement des nouveaux commentaires terminé. ---")
            
        except requests.exceptions.RequestException as e:
            print(f"Error calling Facebook API: {e}")
        except Exception as e:
            print(f"Unexpected error during post fetching/outer loop: {e}")