# instagram_agent/agents.py

import requests
import json
import time
import os
import io
from datetime import datetime, timedelta
from urllib.parse import urljoin, quote

# Django specific imports
from django.conf import settings
from django.utils import timezone
from django.urls import reverse
from django.core.files.base import ContentFile
from django.templatetags.static import static # To potentially resolve static URLs

# Third-party libraries
import openai
import cloudinary
import cloudinary.uploader
from PIL import Image

# Instagram Agent specific models
from .models import (
    InstagramComment, InstagramMessage, ResponseTemplate, BusinessInfo,
    PostPlan, PostIdea, GalleryImage, Event, EventPost
)
from apps.models import SocialPage # Import SocialPage from 'apps'

# --- Configuration ---
# Ensure these are set in your Django settings.py
# settings.IG_ACCESS_TOKEN
# settings.IG_USER_ID
# settings.FB_API_VERSION (usually the same as Facebook's)
# settings.OPENAI_API_KEY
# settings.OPENAI_MODEL
# settings.CLOUDINARY_URL (if using Cloudinary)
# settings.HF_API_TOKEN (if using Hugging Face for image generation)
# settings.HF_MODEL_ID (e.g., "stabilityai/stable-diffusion-xl-base-1.0")
# settings.SITE_URL (Your site's base URL, e.g., "https://example.com")


# Configure Cloudinary (if used)
if hasattr(settings, 'CLOUDINARY_URL') and settings.CLOUDINARY_URL:
    cloudinary.config(cloudinary_url=settings.CLOUDINARY_URL)

class AgentInstagramHelper:
    """
    Handles interactions with the Instagram Graph API and AI services
    for a specific Instagram Business Account linked via SocialPage.
    """
    def __init__(self, social_page_id=None):
        """
        Initializes the helper. Can be tied to a specific SocialPage
        or operate generally using default settings if social_page_id is None.
        """
        self.social_page = None
        self.ig_access_token = None
        self.ig_user_id = None # This is the Instagram Business Account ID

        if social_page_id:
            try:
                self.social_page = SocialPage.objects.get(pk=social_page_id, platform='instagram')
                self.ig_access_token = self.social_page.access_token
                # The 'page_id' field in SocialPage should store the Instagram Business Account ID
                self.ig_user_id = self.social_page.page_id
            except SocialPage.DoesNotExist:
                print(f"❌ ERROR: Instagram SocialPage with ID {social_page_id} not found.")
                # Fallback to potentially global settings if needed, or raise error
                self.ig_access_token = getattr(settings, 'IG_ACCESS_TOKEN', None)
                self.ig_user_id = getattr(settings, 'IG_USER_ID', None)
        else:
             # Use global settings if no specific page is provided
             # NOTE: This might be less desirable if you manage multiple accounts
            self.ig_access_token = getattr(settings, 'IG_ACCESS_TOKEN', None)
            self.ig_user_id = getattr(settings, 'IG_USER_ID', None)

        if not self.ig_access_token or not self.ig_user_id:
            print("❌ WARNING: Instagram Access Token or User ID is missing. API calls will fail.")

        self.graph_api_base = f"https://graph.facebook.com/{getattr(settings, 'FB_API_VERSION', 'v19.0')}"
        self.openai_client = openai.Client(api_key=getattr(settings, 'OPENAI_API_KEY', None))
        self.hf_api_token = getattr(settings, 'HF_API_TOKEN', None)
        self.hf_model_id = getattr(settings, 'HF_MODEL_ID', "stabilityai/stable-diffusion-xl-base-1.0")
        self.hf_api_url = f"https://api-inference.huggingface.co/models/{self.hf_model_id}"
        self.hf_headers = {"Authorization": f"Bearer {self.hf_api_token}"} if self.hf_api_token else {}
        self.language = 'fr' # Default language, consider making this dynamic

    # --- Instagram API Interaction Methods ---

    def _make_graph_api_request(self, method, endpoint, params=None, data=None):
        """Helper to make requests to the Graph API."""
        if not self.ig_access_token:
            raise ValueError("Instagram Access Token is not configured.")

        url = f"{self.graph_api_base}/{endpoint}"
        base_params = {'access_token': self.ig_access_token}
        if params:
            base_params.update(params)

        try:
            if method.upper() == 'GET':
                response = requests.get(url, params=base_params)
            elif method.upper() == 'POST':
                response = requests.post(url, params=base_params, data=data)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

            response.raise_for_status() # Raise HTTPError for bad responses (4xx or 5xx)
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"❌ Graph API Error ({method} {endpoint}): {e}")
            if response is not None:
                print(f"Response Body: {response.text}")
            return None
        except json.JSONDecodeError:
            print(f"❌ Graph API Error: Invalid JSON response from {method} {endpoint}")
            print(f"Response Body: {response.text}")
            return None


    def poster(self, post_text, image_url, is_reel=False):
        """
        Posts content (image or video/reel) to Instagram.
        Instagram requires a multi-step process: create container, check status, publish.
        Args:
            post_text (str): The caption for the post.
            image_url (str): The publicly accessible URL of the image or video.
            is_reel (bool): Set to True if posting a video as a Reel.
        Returns:
            str: The ID of the published media, or None on failure.
        """
        if not self.ig_user_id or not self.ig_access_token:
            print("❌ Instagram Poster: Missing User ID or Access Token.")
            return None
        if not image_url:
            print("❌ Instagram Poster: Image or Video URL is required.")
            return None

        print(f"--- Instagram Post Attempt ---")
        print(f"Caption: {post_text[:50]}...")
        print(f"Media URL: {image_url}")
        print(f"Is Reel: {is_reel}")

        # === Step 1: Create Media Container ===
        print("Step 1: Creating media container...")
        endpoint = f"{self.ig_user_id}/media"
        container_payload = {
            'caption': post_text,
        }
        if is_reel:
            container_payload['media_type'] = 'REELS'
            container_payload['video_url'] = image_url # Use 'video_url' for reels
        else:
            container_payload['image_url'] = image_url # Use 'image_url' for photos

        container_response = self._make_graph_api_request('POST', endpoint, data=container_payload)

        if not container_response or 'id' not in container_response:
            print("❌ Failed to create media container.")
            return None

        creation_id = container_response['id']
        print(f"✅ Container created successfully. ID: {creation_id}")

        # === Step 2: Check Container Status ===
        print("Step 2: Checking container status...")
        status_endpoint = f"{creation_id}"
        status_params = {'fields': 'status_code'}
        status = ''
        max_retries = 12 # ~60 seconds wait time
        retries = 0

        while status != 'FINISHED' and retries < max_retries:
            retries += 1
            status_response = self._make_graph_api_request('GET', status_endpoint, params=status_params)
            status = status_response.get('status_code') if status_response else 'ERROR'

            if status == 'ERROR':
                print(f"❌ Error checking container status for {creation_id}.")
                return None
            if status == 'EXPIRED':
                print(f"❌ Container {creation_id} expired before processing.")
                return None
            if status == 'FINISHED':
                print(f"✅ Container {creation_id} processing finished.")
                break
            if status == 'IN_PROGRESS':
                 print(f"-> Container status: IN_PROGRESS. Waiting 5s... (Attempt {retries}/{max_retries})")
                 time.sleep(5)
            else:
                 print(f"-> Unknown container status: {status}. Waiting 5s...")
                 time.sleep(5)


        if status != 'FINISHED':
            print(f"❌ Container {creation_id} did not finish processing in time.")
            return None

        # === Step 3: Publish Media Container ===
        print("Step 3: Publishing media container...")
        publish_endpoint = f"{self.ig_user_id}/media_publish"
        publish_payload = {'creation_id': creation_id}

        publish_response = self._make_graph_api_request('POST', publish_endpoint, data=publish_payload)

        if publish_response and 'id' in publish_response:
            published_media_id = publish_response['id']
            print(f"✅✅ Instagram content published successfully! Media ID: {published_media_id}")
            return published_media_id
        else:
            print(f"❌ Failed to publish container {creation_id}.")
            return None

    def fetch_media(self, limit=20):
        """Fetches recent media items (posts, reels) for the account."""
        print(f"--- Fetching recent Instagram media (limit {limit})... ---")
        endpoint = f"{self.ig_user_id}/media"
        params = {'fields': 'id,caption,media_type,timestamp,username,comments_count', 'limit': limit}
        media_data = self._make_graph_api_request('GET', endpoint, params=params)
        return media_data.get('data', []) if media_data else []


    def fetch_comments_for_media(self, media_id, limit=50):
        """Fetches comments for a specific media ID."""
        print(f"--- Fetching comments for media ID: {media_id} (limit {limit})... ---")
        endpoint = f"{media_id}/comments"
        # 'username' is commenter's IG username, 'timestamp' is comment time, 'text' is comment message
        params = {'fields': 'id,text,username,timestamp,from{id}', 'limit': limit}
        comments_data = self._make_graph_api_request('GET', endpoint, params=params)
        return comments_data.get('data', []) if comments_data else []


    def send_reply(self, comment_id, reply_text):
        """Sends a reply to a specific Instagram comment."""
        print(f"--- Sending reply to Instagram comment ID: {comment_id}... ---")
        endpoint = f"{comment_id}/replies"
        data = {'message': reply_text}
        response = self._make_graph_api_request('POST', endpoint, data=data)

        if response and 'id' in response:
            print(f"✅ Reply sent successfully. Reply ID: {response['id']}")
            return True
        else:
            print(f"❌ Failed to send reply to comment {comment_id}.")
            return False

    def fetch_direct_messages(self, limit=25):
        """
        Fetches recent direct message threads (conversations).
        NOTE: Requires advanced permissions (instagram_manage_messages).
        This provides threads; fetching individual messages within threads is another step.
        """
        print(f"--- Fetching Instagram DM threads (limit {limit})... ---")
        # This endpoint gets conversation threads involving the business page
        endpoint = f"{self.ig_user_id}/conversations"
        # platform=instagram ensures we only get IG conversations if the page is linked elsewhere
        # 'participants' gives info about the other user in the conversation
        params = {'platform': 'instagram', 'fields': 'id,participants,snippet', 'limit': limit}
        response = self._make_graph_api_request('GET', endpoint, params=params)
        # TODO: Process the response. It contains a list of threads.
        # Need to iterate threads and potentially fetch messages within each using /{thread_id}/messages
        # This part requires careful handling of permissions and potentially complex logic.
        print("⚠️ DM Fetching: Basic thread fetching implemented. Message retrieval within threads needs further development and permissions.")
        return response.get('data', []) if response else []

    def send_direct_message(self, recipient_id, message_text):
        """
        Sends a direct message to a specific Instagram user.
        NOTE: Requires advanced permissions and often only allows replying within 24 hours
        unless specific tags or features are used. Refer to Instagram Messaging API docs.
        """
        print(f"--- Sending DM to recipient ID: {recipient_id}... ---")
        # This endpoint is generally used for sending messages via page's inbox
        endpoint = f"{self.ig_user_id}/messages"
        data = {
            'recipient': json.dumps({'id': recipient_id}),
            'message': json.dumps({'text': message_text})
        }
        # Be cautious with sending unsolicited DMs, check platform policies.
        response = self._make_graph_api_request('POST', endpoint, data=data)

        if response and 'message_id' in response:
            print(f"✅ DM sent successfully. Message ID: {response['message_id']}")
            return True
        else:
            print(f"❌ Failed to send DM to {recipient_id}.")
            return False


    # --- AI Interaction Methods ---
    # NOTE: These methods are very similar to the Facebook agent.
    # Consider refactoring into a BaseAgentHelper class.

    def analyze_interaction(self, text):
        """Analyzes text (comment or DM) for sentiment, intent, urgency using OpenAI."""
        if not self.openai_client.api_key:
            print("❌ OpenAI API key not configured.")
            return {"sentiment": "neutral", "intent": "other", "urgency": "low"}
        try:
            # Simple prompt, adjust as needed for better accuracy
            prompt = f"""Analyze the following message for sentiment, user intent, and urgency.
Respond ONLY with a JSON object with keys "sentiment", "intent", and "urgency".
Sentiment values: "positive", "neutral", "negative".
Intent values: "{'", "'.join([c[0] for c in ResponseTemplate.CATEGORY_CHOICES])}".
Urgency values: "high", "medium", "low".

Message: "{text}"

JSON Response:"""
            response = self.openai_client.chat.completions.create(
                model=getattr(settings, 'OPENAI_MODEL', 'gpt-3.5-turbo'),
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2, # Low temperature for classification tasks
                response_format={"type": "json_object"}
            )
            result = json.loads(response.choices[0].message.content)
            # Validate results against choices
            valid_sentiment = result.get('sentiment') in [c[0] for c in InstagramComment.SENTIMENT_CHOICES]
            valid_intent = result.get('intent') in [c[0] for c in InstagramComment.INTENT_CHOICES]
            valid_urgency = result.get('urgency') in [c[0] for c in InstagramComment.URGENCY_CHOICES]

            return {
                "sentiment": result.get('sentiment', 'neutral') if valid_sentiment else 'neutral',
                "intent": result.get('intent', 'other') if valid_intent else 'other',
                "urgency": result.get('urgency', 'low') if valid_urgency else 'low'
            }
        except Exception as e:
            print(f"❌ OpenAI Analysis Error: {e}")
            return {"sentiment": "neutral", "intent": "other", "urgency": "low"}


    def generate_ai_reply(self, message_text, username, intent='other', business_override=None):
        """Generates an AI reply using OpenAI based on message, intent, and business info."""
        if not self.openai_client.api_key:
            print("❌ OpenAI API key not configured.")
            return "Merci pour votre message !"

        try:
            # Fetch business info specific to the user managing this agent, if available
            business_info = business_override
            if not business_info and self.social_page and self.social_page.user:
                 # Check if related BusinessInfo exists
                try:
                    business_info = self.social_page.user.ig_business_info
                except BusinessInfo.DoesNotExist:
                     print(f"⚠️ No BusinessInfo found for user {self.social_page.user.username}. Using generic context.")


            business_context = business_info.description if business_info else "You are a helpful assistant for our Instagram page."
            business_name = business_info.name if business_info else "our page"
            lang = business_info.language if business_info else self.language

            # Try to find a specific template for the intent first
            template = ResponseTemplate.objects.filter(category=intent, active=True, user=self.social_page.user if self.social_page else None).first()
            cta_url = self.get_cta_url(intent) # Get potential form URL

            prompt_parts = [
                f"Act as a friendly and professional social media assistant for '{business_name}' in {lang}.",
                f"Business Context: {business_context}",
                f"You received a message from '{username}'.",
                f"User's message: \"{message_text}\"",
                f"The analyzed intent is: {intent}."
            ]

            if template:
                prompt_parts.append(f"Consider using this template as inspiration (adapt it naturally, don't just copy): \"{template.message_template.format(username=username)}\"") # Use .format for {username}
            elif intent != 'other':
                 prompt_parts.append(f"Craft a helpful reply related to the user's intent ({intent}).")
            else:
                 prompt_parts.append("Provide a general, helpful, and concise response.")

            if cta_url:
                prompt_parts.append(f"If relevant, naturally encourage the user to visit this link for more details: {cta_url}")

            prompt_parts.append("Keep the reply concise, friendly, and appropriate for Instagram.")
            prompt_parts.append("Respond directly with the reply text, without any introductory phrases like 'Here is the reply:'.")

            full_prompt = "\n".join(prompt_parts)

            response = self.openai_client.chat.completions.create(
                model=getattr(settings, 'OPENAI_MODEL', 'gpt-3.5-turbo'),
                messages=[{"role": "user", "content": full_prompt}],
                temperature=0.7,
                max_tokens=150
            )
            ai_reply = response.choices[0].message.content.strip()

            # Basic safety check
            if not ai_reply or len(ai_reply) < 5:
                 print("⚠️ AI reply was empty or too short. Falling back.")
                 return template.message_template.format(username=username) if template else "Merci pour votre message !"

            return ai_reply

        except Exception as e:
            print(f"❌ OpenAI Reply Generation Error: {e}")
            # Fallback reply
            return f"Bonjour {username}, merci pour votre message ! Nous reviendrons vers vous bientôt."


    def get_cta_url(self, intent):
        """Generates the absolute URL for public forms based on intent."""
        form_intents = ['appointment', 'feedback', 'question', 'purchase']
        if intent in form_intents and self.social_page:
            try:
                # Assuming your public form URL name is prefixed like 'ig_public_forms_page'
                relative_url = reverse('ig_public_forms_page', kwargs={'form_to_show': intent})
                base_url = getattr(settings, 'SITE_URL', None)
                if not base_url:
                    print("⚠️ WARNING: SITE_URL is not set in settings.py. CTA URL will be relative.")
                    return relative_url
                return urljoin(base_url, relative_url)
            except Exception as e:
                print(f"❌ Error reversing CTA form URL for intent '{intent}': {e}")
                return None
        # Fallback to check templates if form URL fails or intent doesn't match forms
        if self.social_page and self.social_page.user:
            template = ResponseTemplate.objects.filter(category=intent, active=True, user=self.social_page.user).first()
            return template.cta_url if template and template.cta_url else None
        return None


    def generate_post_idea(self, user_info_text, post_day_str, post_number_int, previous_idea_text=None):
        """Generates a post idea using OpenAI."""
        if not self.openai_client.api_key:
            return "Error: OpenAI key missing."
        if not user_info_text or len(user_info_text) < 10:
             return "Error: Business info is too short or missing."

        prompt = f"""Business Info: "{user_info_text}".
Generate a short, engaging Instagram post idea for {post_day_str}, post #{post_number_int}.
The idea should be suitable for an image or reel.
If a previous idea is provided, make this one different: "{previous_idea_text or 'N/A'}".
Respond ONLY with the text of the post idea itself."""
        try:
            response = self.openai_client.chat.completions.create(
                model=getattr(settings, 'OPENAI_MODEL', 'gpt-3.5-turbo'),
                messages=[{"role": "user", "content": prompt}],
                temperature=0.8,
                max_tokens=100
            )
            idea = response.choices[0].message.content.strip()
            # Remove potential quotes added by the AI
            idea = idea.strip('"')
            print(f"✅ Generated IG Post Idea: '{idea}'")
            return idea
        except Exception as e:
            print(f"❌ OpenAI Post Idea Generation Error: {e}")
            return "Error generating post idea."


    def generate_image_prompt(self, idea_text):
        """Generates an image generation prompt from a post idea using OpenAI."""
        if not self.openai_client.api_key:
            return "Error: OpenAI key missing."

        prompt = f"""Based on this Instagram post idea: "{idea_text}"
Generate a concise, visually descriptive prompt in English for an AI image generation model (like Stable Diffusion or DALL-E).
Focus on creating an appealing image for social media.
Respond ONLY with the image prompt text."""
        try:
            response = self.openai_client.chat.completions.create(
                model=getattr(settings, 'OPENAI_MODEL', 'gpt-3.5-turbo'),
                messages=[{"role": "user", "content": prompt}],
                temperature=0.7,
                max_tokens=80
            )
            image_prompt = response.choices[0].message.content.strip()
            print(f"✅ Generated Image Prompt: '{image_prompt}'")
            return image_prompt
        except Exception as e:
            print(f"❌ OpenAI Image Prompt Generation Error: {e}")
            # Fallback prompt
            return "A vibrant social media graphic related to the post idea."


    def generate_image_from_idea(self, idea_text):
        """Generates an image using Hugging Face/Cloudinary based on the idea."""
        image_prompt = self.generate_image_prompt(idea_text)
        if image_prompt.startswith("Error:"):
            return None # Propagate error

        if not self.hf_api_token:
             print("❌ Hugging Face API token not configured. Cannot generate image.")
             return None

        print(f"--- Generating image with Hugging Face using prompt: '{image_prompt}' ---")
        payload = {"inputs": image_prompt}
        retries = 3
        img_bytes = None

        for attempt in range(retries):
            try:
                response = requests.post(self.hf_api_url, headers=self.hf_headers, json=payload, timeout=45) # Increased timeout
                response.raise_for_status()
                # Check content type for image
                if 'image' in response.headers.get('content-type', ''):
                    img_bytes = response.content
                    print("✅ Image generated successfully from Hugging Face.")
                    break # Exit loop on success
                else:
                    print(f"⚠️ HF Response is not an image. Content-Type: {response.headers.get('content-type')}. Body: {response.text[:200]}...")
                    # Handle potential loading time message from HF
                    if response.status_code == 200 and 'estimated_time' in response.text:
                        wait_time = int(json.loads(response.text).get('estimated_time', 15)) + 5 # Add buffer
                        print(f"Model loading, waiting {wait_time} seconds...")
                        time.sleep(wait_time)
                        continue # Retry the request
                    else: # Other non-image response
                        time.sleep(5 + attempt * 5) # Exponential backoff

            except requests.exceptions.RequestException as e:
                print(f"❌ HF Image Generation Error (Attempt {attempt+1}/{retries}): {e}")
                time.sleep(5 + attempt * 5) # Exponential backoff
            except Exception as e: # Catch other potential errors
                print(f"❌ Unexpected Error during HF request (Attempt {attempt+1}/{retries}): {e}")
                time.sleep(5 + attempt * 5)

        if not img_bytes:
             print("❌ Failed to generate image after multiple attempts.")
             return None

        # --- Upload to Cloudinary ---
        if hasattr(settings, 'CLOUDINARY_URL') and settings.CLOUDINARY_URL:
            print("--- Uploading generated image to Cloudinary... ---")
            try:
                upload_result = cloudinary.uploader.upload(
                    img_bytes,
                    folder="instagram_agent_posts", # Optional: organize uploads
                    public_id=f"ig_post_{int(time.time())}" # Optional: custom public ID
                )
                public_url = upload_result.get('secure_url')
                if public_url:
                    print(f"✅ Image uploaded to Cloudinary: {public_url}")
                    return public_url
                else:
                    print("❌ Cloudinary upload failed, result missing URL.")
                    return None
            except Exception as e:
                print(f"❌ Cloudinary Upload Error: {e}")
                return None
        else:
             print("⚠️ Cloudinary not configured. Image generated but not uploaded.")
             # If not using Cloudinary, you might save locally and return a static URL
             # This requires MEDIA_ROOT, MEDIA_URL settings and careful path handling.
             # Example (Simple local save, needs refinement for production):
             try:
                 img = Image.open(io.BytesIO(img_bytes))
                 filename = f"ig_post_{int(time.time())}.png"
                 filepath = os.path.join(settings.MEDIA_ROOT, 'generated_images', filename) # Assumes MEDIA_ROOT/generated_images exists
                 os.makedirs(os.path.dirname(filepath), exist_ok=True)
                 img.save(filepath)
                 static_url = static(f'generated_images/{filename}') # Requires {% load static %} in template
                 print(f"✅ Image saved locally. Access via static URL: {static_url} (Ensure static files are configured)")
                 return static_url # Or return filepath depending on how you serve media
             except Exception as e:
                 print(f"❌ Error saving image locally: {e}")
                 return None


    # --- Core Processing Logic ---

    def process_new_comments_and_reply(self):
        """Fetches new comments for recent media, analyzes, replies, and saves."""
        if not self.ig_user_id or not self.ig_access_token:
            print("❌ Cannot process comments: Missing Instagram User ID or Access Token.")
            return

        print(f"\n[{timezone.now()}] IG: Starting comment processing...")
        recent_media = self.fetch_media(limit=10) # Check last 10 posts

        if not recent_media:
            print("--- IG: No recent media found to check for comments.")
            return

        new_comments_found = 0
        for media in recent_media:
            media_id = media['id']
            comments = self.fetch_comments_for_media(media_id, limit=50) # Get up to 50 comments per post

            if not comments:
                continue

            print(f"--- IG: Checking {len(comments)} comments for media {media_id}...")
            for comment_data in comments:
                try:
                    comment_id = comment_data['id']
                    # Use get_or_create to avoid processing duplicates
                    obj, created = InstagramComment.objects.get_or_create(
                        comment_id=comment_id,
                        social_page=self.social_page, # Link to the specific SocialPage
                        defaults={
                            'media_id': media_id,
                            'message': comment_data.get('text', ''),
                            'author_username': comment_data.get('username', 'Unknown'),
                            'author_id': comment_data.get('from', {}).get('id'),
                            'published_at': datetime.fromisoformat(comment_data['timestamp'].replace('Z', '+00:00')),
                            'processed': False, # Mark as not processed initially if created
                            'responded': False,
                        }
                    )

                    if created:
                        new_comments_found += 1
                        print(f"-> IG: New comment {comment_id} by {obj.author_username} found. Analyzing...")
                        # Analyze only if newly created
                        analysis = self.analyze_interaction(obj.message)
                        obj.sentiment = analysis['sentiment']
                        obj.intent = analysis['intent']
                        obj.urgency = analysis['urgency']

                        # Generate and send reply if appropriate (e.g., not just 'positive' feedback)
                        # Customize this logic based on your needs
                        if obj.intent != 'feedback' or obj.sentiment != 'positive':
                             print(f"-> IG: Generating reply for intent '{obj.intent}'...")
                             reply_text = self.generate_ai_reply(obj.message, obj.author_username, obj.intent)
                             if reply_text:
                                 # Send the reply via Instagram API
                                 reply_sent = self.send_reply(obj.comment_id, reply_text)
                                 if reply_sent:
                                     obj.responded = True
                                     obj.response_text = reply_text
                                     print(f"-> IG: Reply sent to comment {comment_id}.")
                                 else:
                                     print(f"-> IG: Failed to send reply for comment {comment_id}.")

                        obj.processed = True # Mark as processed after analysis/reply attempt
                        obj.save()

                except KeyError as e:
                    print(f"❌ IG Error: Missing key '{e}' in comment data for media {media_id}. Skipping comment.")
                except Exception as e:
                    print(f"❌ IG Error: Unexpected error processing comment {comment_data.get('id', 'N/A')} on media {media_id}: {e}")

        print(f"--- IG: Comment processing finished. Found {new_comments_found} new comments.")

    def process_inbox_conversations(self):
        """Fetches new DMs, analyzes, replies, and saves."""
        if not self.ig_user_id or not self.ig_access_token:
            print("❌ Cannot process DMs: Missing Instagram User ID or Access Token.")
            return

        print(f"\n[{timezone.now()}] IG: Starting DM processing...")
        # Placeholder: Implement full DM fetching and processing logic
        # 1. Fetch conversation threads using fetch_direct_messages()
        # 2. For each thread, fetch recent messages (e.g., /{thread_id}/messages)
        # 3. Use get_or_create for InstagramMessage model based on message_id
        # 4. If created:
        #    - Analyze message using analyze_interaction()
        #    - Generate reply using generate_ai_reply()
        #    - Send reply using send_direct_message() (Check 24-hour window/policy)
        #    - Update InstagramMessage object in DB (sentiment, intent, responded, etc.)
        #    - Mark as processed
        print("⚠️ DM Processing: Fetching and replying to DMs needs implementation based on API docs and permissions.")
        # Example call (will only fetch threads for now)
        threads = self.fetch_direct_messages(limit=10)
        if threads:
            print(f"--- IG: Fetched {len(threads)} recent DM threads. Further processing needed.")
        else:
            print("--- IG: No recent DM threads found or error fetching.")

        print(f"--- IG: DM processing finished (basic thread fetch).")
