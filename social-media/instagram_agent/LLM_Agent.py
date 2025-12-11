# instagram_agent/LLM_Agent.py

import io
import json
import os
from datetime import datetime

# Django Imports
from django.conf import settings

# Third-Party Imports
import google.generativeai as genai
from PIL import Image
import fitz # PyMuPDF (if PDF processing needed)

# --- Configuration ---
# Ensure GENAI_API_KEY is in settings.py
try:
    genai.configure(api_key="AIzaSyCFJHl7ZNb7sb3ck9VWQ0gykeFmFLAILfI")
except AttributeError:
    print("❌ WARNING: settings.GENAI_API_KEY not found. LLM Agent features will fail.")
except Exception as e:
    print(f"❌ ERROR configuring Google AI: {e}")


# --- Prompts (Adapt specifically for Instagram if needed) ---

GENERATE_POST_DATA_PROMPT_INSTAGRAM = """
You are an expert social media copywriter for Instagram event marketing.
Generate an engaging Instagram post (caption and title suggestion) for an event reminder.

### Event Information:
Title: {event_title}
Description: {event_description}
Start Date: {event_start_date}
End Date: {event_end_date}
Location: {event_place}
City: {event_city}
Activity Type: {event_type}
Language: {event_language}
Free Event: {event_free}
Price: {event_price}
Currency: {event_currency}
CTA Link (optional): {cta_link}

### Post Details:
- Platform: Instagram
- Reminder: {reminder_day} (e.g., J-15, J-1, D+1) - Calculate the specific date based on this relative day.
- Scheduled Time: {publish_time}
- Objective: Create excitement, inform, encourage engagement (likes, comments, shares), and drive registrations/interest via the CTA Link. Include relevant Instagram hashtags.
- Tone: Energetic, friendly, visually oriented. Use emojis appropriately.
- Language: Use the specified event language ({event_language}).

### Expected Output Format (JSON only - no extra text, comments, or markdown):
{{
  "title": "Short, catchy IG title/hook (max 100 chars)",
  "generated_content": "Full Instagram caption. MUST include relevant hashtags (e.g., #{event_city}, #{event_type}, #EventName). Include emojis. Ensure the CTA link is naturally integrated if provided.",
  "media_file_path": "",
  "status": "pending"
}}

⚠️ Important: Return **only a valid JSON object**.
"""

EXTRACT_PROGRAM_PROMPT = """
You are an expert cultural event analyst.
Analyze the following image(s), each representing a page of an event program.
Identify and structure all details for each distinct event found.

Return ONLY a clean, valid JSON array with this structure:
[
  {{
    "titre": "Event Title",
    "description": "Detailed event description.",
    "date_debut": "YYYY-MM-DDTHH:MM:SS format (or YYYY-MM-DD if time unknown)",
    "date_fin": "YYYY-MM-DDTHH:MM:SS format (optional, if different from start)",
    "horaires": ["Time info 1", "Time info 2"],
    "lieu": "Venue Name",
    "ville": "City",
    "langue": ["Language1", "Language2"],
    "type_activite": "Category (e.g., Concert, Workshop, Exhibition)",
    "recurrent": false,
    "gratuit": true or false or null (if unknown),
    "montant": decimal number (e.g., 150.00) or null,
    "devise": "Currency Code (e.g., MAD, EUR)",
    "periodicite": "Recurrence pattern (e.g., Weekly, Daily) or null",
    "status_publication": "non_valide",
    "cta_link": "Registration/Info URL (optional)",
    "rappels": ["J-30", "J-15", "J-5"],
    "documents": ["doc_ref1.pdf"]
  }}
]
"""

# --- LLM Agent Class ---

class LLM_Agent:
    """Uses Google Generative AI for text generation and analysis."""
    def __init__(self, model_name="gemini-2.0-flash"): # Use a specific available model
        self.model_name = model_name
        try:
            self.model = genai.GenerativeModel(self.model_name)
            print(f"✅ LLM Agent initialized with model: {self.model_name}")
        except Exception as e:
            print(f"❌ ERROR initializing GenerativeModel ({self.model_name}): {e}")
            self.model = None

    def _pdf_to_pil_images(self, pdf_path, zoom=1.5):
        """Converts PDF pages to PIL Images using PyMuPDF."""
        images = []
        try:
            pdf_doc = fitz.open(pdf_path)
            print(f"--- Converting PDF '{os.path.basename(pdf_path)}' ({len(pdf_doc)} pages) to images...")
            for page_index in range(len(pdf_doc)):
                page = pdf_doc.load_page(page_index)
                # Increase zoom for potentially better OCR/analysis
                pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
                img_bytes = pix.tobytes("png")
                img = Image.open(io.BytesIO(img_bytes))
                images.append(img)
            pdf_doc.close()
            print(f"--- PDF conversion successful: {len(images)} images generated.")
        except Exception as e:
            print(f"❌ ERROR converting PDF to images: {e}")
        return images

    def extract_program_info(self, file_path):
        """Extracts event information from PDF or image files."""
        if not self.model:
            print("❌ LLM model not initialized. Cannot extract program info.")
            return None

        inputs = [EXTRACT_PROGRAM_PROMPT]
        file_type = "Unknown"
        try:
            if file_path.lower().endswith('.pdf'):
                file_type = "PDF"
                pages = self._pdf_to_pil_images(file_path)
                if not pages: return None
                inputs.extend(pages)
            elif file_path.lower().endswith(('.png', '.jpg', '.jpeg', '.webp')):
                file_type = "Image"
                img = Image.open(file_path)
                inputs.append(img)
            else:
                print(f"❌ Unsupported file type for program extraction: {file_path}")
                return None

            print(f"--- Sending {file_type} data to LLM for extraction... ---")
            # Increased safety settings might be needed for document analysis
            safety_settings = {
                'HARM_CATEGORY_HATE_SPEECH': 'BLOCK_NONE',
                'HARM_CATEGORY_HARASSMENT': 'BLOCK_NONE',
                'HARM_CATEGORY_SEXUALLY_EXPLICIT' : 'BLOCK_NONE',
                'HARM_CATEGORY_DANGEROUS_CONTENT' : 'BLOCK_NONE'
            }
            response = self.model.generate_content(inputs, safety_settings=safety_settings)

            # Debugging: Print raw response
            # print("--- LLM Raw Response Text ---")
            # print(response.text)
            # print("-----------------------------")

            # Clean the response text to get only the JSON part
            text = response.text.strip()
            # Remove markdown code blocks and potential explanations
            json_match = text.find('[')
            json_end_match = text.rfind(']')
            if json_match != -1 and json_end_match != -1:
                 cleaned_text = text[json_match:json_end_match+1]
            else:
                 # Fallback: try removing ```json and ```
                 cleaned_text = text.replace("```json", "").replace("```", "").strip()


            # Attempt to parse the JSON
            try:
                data = json.loads(cleaned_text)
                print(f"✅ Successfully extracted data for {len(data)} event(s).")
                return data
            except json.JSONDecodeError as json_err:
                print(f"❌ LLM JSON Parsing Error: {json_err}")
                print(f"--- Received Text (cleaned): ---\n{cleaned_text}\n-------------------------")
                return None

        except Exception as e:
            print(f"❌ ERROR during LLM program extraction: {e}")
            # Log the full traceback for detailed debugging if needed
            # import traceback
            # traceback.print_exc()
            return None

    def GeneratePostData(self, **kwargs):
        """
        Generates Instagram post content (title, caption) using the LLM.
        Accepts event details as keyword arguments.
        """
        if not self.model:
            print("❌ LLM model not initialized. Cannot generate post data.")
            return None

        try:
            # Format the prompt with provided event details
            prompt = GENERATE_POST_DATA_PROMPT_INSTAGRAM.format(**kwargs)

            # print(f"--- Sending prompt to LLM for Instagram post generation... ---")
            # print(f"Prompt Context: {kwargs.get('event_title', '')} - {kwargs.get('reminder_day', '')}")

            response = self.model.generate_content(prompt)
            text = response.text.strip()
            cleaned_text = text.replace("```json", "").replace("```", "").strip()

            try:
                data = json.loads(cleaned_text)
                # Basic validation
                if 'title' in data and 'generated_content' in data:
                    print(f"✅ LLM generated post data successfully for {kwargs.get('reminder_day', '')}.")
                    return data
                else:
                    print("❌ LLM post data response missing required keys (title/generated_content).")
                    print(f"--- Received Text (cleaned): ---\n{cleaned_text}\n-------------------------")
                    return None
            except json.JSONDecodeError as json_err:
                print(f"❌ LLM JSON Parsing Error (Post Data): {json_err}")
                print(f"--- Received Text (cleaned): ---\n{cleaned_text}\n-------------------------")
                return None

        except KeyError as e:
             print(f"❌ ERROR: Missing key '{e}' in event data provided to GeneratePostData.")
             return None
        except Exception as e:
            print(f"❌ ERROR during LLM post generation: {e}")
            return None

    def RegeneratePostData(self, original_post_data, additional_instructions):
        """
        Regenerates Instagram post content based on previous data and new instructions.
        (This needs adaptation based on how you store/pass original_post_data)
        """
         # This function requires more context on how original_post_data is structured
         # and how you want to integrate the additional_instructions into the prompt.
         # Placeholder implementation:
        if not self.model: return None
        print("⚠️ RegeneratePostData for Instagram needs specific prompt implementation.")
        # Example: Combine original data + instructions into a new prompt
        # based on GENERATE_POST_DATA_PROMPT_INSTAGRAM
        return None # Placeholder
