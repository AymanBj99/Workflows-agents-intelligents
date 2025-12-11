import google.generativeai as genai
from PIL import Image
import fitz  # PyMuPDF
import io, json, os
from django.conf import settings

genai.configure(api_key=settings.GENAI_API_KEY)


GENERATE_POST_DATA_PROMPT = """
You are an expert social media copywriter specialized in event marketing. 
Your task is to generate an engaging Facebook post for an upcoming event, 
scheduled to be published a specific number of days before the event (based on the J-X reminder value).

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
Currency :{event_currency}
CTA Link (optional): {cta_link}


### Post Details:
- Reminder: {reminder_day}  (Example: J-30, J-7, J-1), for the reminders you have to calculate the the day of each reminder (Example : if the event day is 10/10/2025 the J-1 is 09/10/2025, if its j-10 its mean the day of the event - 10 days )
- Scheduled Time: {publish_time}
- Objective: Write a post that fits this specific time before the event — informative, motivating, and encouraging engagement. **It MUST include a clear Call-to-Action (CTA) encouraging users to register using the provided CTA Link.**
- Tone: Professional, friendly, and audience-focused.
- Language: Same as the event language.  

### Expected Output Format (JSON only — no extra text):
{{
  "title": "Short, catchy post title (max 120 characters)",
  "generated_content": "Full text of the post. Include emojis where relevant and an engaging call to action. the link shouldn't be repeated.",
  "media_file_path": "Leave empty ('') if the image should be AI-generated, or provide a filename/path if already available.",
  "status": "pending"
}}

⚠️ Important:
- Return **only a valid JSON object** with no comments, markdown, or explanations.
- Do NOT include introductory or closing sentences.
"""


EXTRACT_PROGRAM_PROMPT = """
Tu es un expert en analyse d’événements culturels.
À partir des images suivantes (chaque image représente une page du programme),
identifie et structure toutes les informations relatives à chaque événement.

Retourne un JSON propre et bien formaté avec cette structure :

[
   {
    "titre": "",
    "description": "",
    "date_debut": "",
    "date_fin": "",
    "horaires": [], # 
    "lieu": "",
    "ville": "",
    "langue": [], # the language of the event text
    "type_activité": "",
    "recurrent": false,
    "gratuit": null,
    "montant": null,
    "devise": "MAD",
    "periodicité": null,
    "status_publication": "non_validé",
    "cta_link": "",
    "rappels": ["J-30","J-15","J-5"],
    "documents": []
  }
]
⚠️ Retourne UNIQUEMENT le JSON, sans explication ni texte supplémentaire.
"""

class LLM_Agent:
    def __init__(self):
        self.model_name = "gemini-2.0-flash"
        self.model = genai.GenerativeModel(self.model_name)

    def _pdf_to_pil_images(self, pdf_path, zoom=1.0):
        """
        Convertit chaque page PDF en image PIL (utilise fitz/PyMuPDF)
        """
        pdf_doc = fitz.open(pdf_path)
        images = []

        for page_index in range(len(pdf_doc)):
            page = pdf_doc.load_page(page_index)
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom))
            img = Image.open(io.BytesIO(pix.tobytes("png")))
            images.append(img)

        pdf_doc.close()
        return images

    def extract_program_info(self, file_path):
        """
        Convertit chaque page du PDF en image, puis envoie les images à Gemini pour extraction.
        """
        try:
            # 1️⃣ Convert PDF to images (using fitz)
            if file_path.lower().endswith('.pdf') :
                pages = self._pdf_to_pil_images(file_path)
                print(f"Converted {len(pages)} pages from PDF.")

                # 2️⃣ Build input for Gemini (prompt + list of PIL images)
                inputs = [EXTRACT_PROGRAM_PROMPT] + pages

            elif file_path.lower().endswith(('.png', '.jpg', '.jpeg')):
                img = Image.open(file_path)
                print(f"Processing single image file.")

                # 2️⃣ Build input for Gemini (prompt + single PIL image)
                inputs = [EXTRACT_PROGRAM_PROMPT, img]

            # 3️⃣ Generate content
            response = self.model.generate_content(inputs)
            text = response.text.strip()
            text = text.replace("```json", "").replace("```", "").strip()
            # save the text to a file
            with open("extracted_program.json", "w", encoding="utf-8") as f:
                f.write(text)

            # 4️⃣ Try to parse JSON
            try:
                data = json.loads(text)
                return data
            except json.JSONDecodeError:
                print("Erreur JSON :", text)
                return None

        except Exception as e:
            print(f"Erreur lors du traitement du PDF : {e}")
            return None

    def GeneratePostData(self, event_info):
        input = GENERATE_POST_DATA_PROMPT + "\n Here is the event information : \n"+event_info 
        print(event_info)
        with open("prompt.txt", 'w', encoding='utf-8') as f: 
            f.write(input)
            f.close()
        response = self.model.generate_content(input)
        text = response.text.strip()
        text = text.replace("```json", "").replace("```", "").strip()

        return json.loads(text)
    
    def RegeneratePostData(self, event_info, post_details, additional_instructions=None):
        """
        Regenerates a single post based on the original event info and specific post details,
        with optional user instructions.
        """
        prompt = GENERATE_POST_DATA_PROMPT.replace("Your task is to generate", "Your task is to REGENERATE")
        
        # Format the event and post info into the prompt structure
        input_data = (
            prompt + 
            f"\n\n### Original Event Information:\n{event_info}" +
            f"\n\n### Post Details to Regenerate:\n{post_details}"
        )
        
        if additional_instructions:
            input_data += f"\n\n### User Feedback/Instructions:\n{additional_instructions}"
        
        response = self.model.generate_content(input_data)
        text = response.text.strip()
        text = text.replace("```json", "").replace("```", "").strip()
        
        try:
            data = json.loads(text)
            return data
        except json.JSONDecodeError:
            print("Erreur JSON lors de la regénération :", text)
            return None