#!/usr/bin/env python3
"""
ImagePDF Converter Telegram Bot
Production-grade bot for converting Images to PDF and PDF to Images
"""

import asyncio
import logging
import os
import re
import shutil
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional

import fitz  # PyMuPDF
import img2pdf
from dotenv import load_dotenv
from natsort import natsorted
from PIL import Image
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.constants import ChatAction
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[
        logging.FileHandler("bot.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Constants
BOT_TOKEN = os.getenv("BOT_TOKEN")
TEMP_DIR = Path("temp")
MAX_PDF_SIZE_MB = 20
MAX_PDF_PAGES = 100
SESSION_TIMEOUT_MINUTES = 10
SUPPORTED_IMAGE_FORMATS = {".jpg", ".jpeg", ".png", ".webp"}

# States for ConversationHandler
IDLE, COLLECTING_IMAGES, WAITING_PDF, CHOOSING_MODE = range(4)

# Session storage
user_sessions: Dict = {}


class UserSession:
    """Manages per-user session data"""
    
    def __init__(self, chat_id: int):
        self.chat_id = chat_id
        self.images: List[Path] = []
        self.temp_dir = TEMP_DIR / str(chat_id)
        self.temp_dir.mkdir(parents=True, exist_ok=True)
        self.created_at = datetime.now()
        self.pdf_path: Optional[Path] = None
        
    def add_image(self, image_path: Path):
        """Add image to session"""
        self.images.append(image_path)
        
    def cleanup(self):
        """Clean up temporary files"""
        if self.temp_dir.exists():
            shutil.rmtree(self.temp_dir)
            logger.info(f"Cleaned up session for user {self.chat_id}")
            
    def is_expired(self) -> bool:
        """Check if session has expired"""
        return datetime.now() - self.created_at > timedelta(minutes=SESSION_TIMEOUT_MINUTES)


def sanitize_filename(filename: str) -> str:
    """Sanitize filename for security"""
    # Remove any path components
    filename = os.path.basename(filename)
    # Remove problematic characters
    filename = re.sub(r'[^\w\s.-]', '', filename)
    return filename


def get_session(chat_id: int) -> UserSession:
    """Get or create user session"""
    if chat_id not in user_sessions:
        user_sessions[chat_id] = UserSession(chat_id)
    return user_sessions[chat_id]


def clear_session(chat_id: int):
    """Clear user session"""
    if chat_id in user_sessions:
        user_sessions[chat_id].cleanup()
        del user_sessions[chat_id]


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start command handler"""
    await update.message.reply_text(
        "🎉 Welcome to ImagePDF Converter Bot!\n\n"
        "Use /help to see all available commands."
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Help command with detailed usage guide"""
    help_text = """
📚 **ImagePDF Converter Bot - Command Guide**

**Available Commands:**

🔹 **/pdf** - Convert images to PDF
   • Upload single or multiple images
   • Upload a ZIP file containing images
   • Images are automatically sorted (1.jpg, 2.jpg, 10.jpg)
   • Send /done when finished uploading
   • Use /cancel to abort

🔹 **/img** - Convert PDF to images
   • Upload a PDF file (max 20MB)
   • Maximum 100 pages supported
   • Choose output mode:
     1️⃣ Receive images page-by-page
     2️⃣ Receive all images as ZIP file

🔹 **/help** - Show this help message

🔹 **/cancel** - Cancel current operation

**Supported Image Formats:**
• JPG/JPEG
• PNG
• WEBP

**Limits:**
• PDF max size: 20MB
• PDF max pages: 100
• Session timeout: 10 minutes

**Step-by-Step Usage:**

**For Images → PDF:**
1. Send /pdf command
2. Upload your images (one by one or as ZIP)
3. Send /done when finished
4. Receive your merged PDF!

**For PDF → Images:**
1. Send /img command
2. Upload your PDF file
3. Choose delivery mode (buttons will appear)
4. Receive your images!

❓ Need help? Contact support or check the documentation.
"""
    await update.message.reply_text(help_text, parse_mode="Markdown")


async def pdf_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start PDF conversion workflow"""
    chat_id = update.effective_chat.id
    clear_session(chat_id)  # Clear any existing session
    session = get_session(chat_id)
    
    await update.message.reply_text(
        "📸 **Image to PDF Converter**\n\n"
        "Please upload your images:\n"
        "• Send images one by one, or\n"
        "• Send multiple images at once, or\n"
        "• Send a ZIP file containing images\n\n"
        "When you're done, send /done to create the PDF.\n"
        "Use /cancel to abort.",
        parse_mode="Markdown"
    )
    
    return COLLECTING_IMAGES


async def collect_images(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Collect images from user"""
    chat_id = update.effective_chat.id
    session = get_session(chat_id)
    
    # Check session timeout
    if session.is_expired():
        await update.message.reply_text(
            "⏱️ Session timeout! Please start again with /pdf"
        )
        clear_session(chat_id)
        return ConversationHandler.END
    
    try:
        # Handle photo messages
        if update.message.photo:
            await update.message.reply_chat_action(ChatAction.TYPING)
            
            # Get the largest photo
            photo = update.message.photo[-1]
            file = await context.bot.get_file(photo.file_id)
            
            # Save to session directory
            file_path = session.temp_dir / f"image_{len(session.images) + 1}.jpg"
            await file.download_to_drive(file_path)
            session.add_image(file_path)
            
            await update.message.reply_text(
                f"✅ Image {len(session.images)} received! "
                f"Send more images or /done to create PDF."
            )
            
        # Handle document messages (images or ZIP)
        elif update.message.document:
            await update.message.reply_chat_action(ChatAction.TYPING)
            
            document = update.message.document
            file_name = sanitize_filename(document.file_name)
            file_ext = Path(file_name).suffix.lower()
            
            # Handle ZIP files
            if file_ext == ".zip":
                file = await context.bot.get_file(document.file_id)
                zip_path = session.temp_dir / "upload.zip"
                await file.download_to_drive(zip_path)
                
                # Extract ZIP
                try:
                    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                        zip_ref.extractall(session.temp_dir)
                    
                    # Find all images in extracted files
                    extracted_images = []
                    for item in session.temp_dir.rglob("*"):
                        if item.is_file() and item.suffix.lower() in SUPPORTED_IMAGE_FORMATS:
                            extracted_images.append(item)
                    
                    if not extracted_images:
                        await update.message.reply_text(
                            "❌ No valid images found in ZIP. Please upload a ZIP containing images."
                        )
                    else:
                        session.images.extend(extracted_images)
                        await update.message.reply_text(
                            f"✅ Extracted {len(extracted_images)} images from ZIP!\n"
                            f"Total images: {len(session.images)}\n"
                            f"Send /done to create PDF or upload more images."
                        )
                    
                    # Remove ZIP file
                    zip_path.unlink()
                    
                except zipfile.BadZipFile:
                    await update.message.reply_text(
                        "❌ Invalid ZIP file. Please upload a valid ZIP archive."
                    )
                    
            # Handle image documents
            elif file_ext in SUPPORTED_IMAGE_FORMATS:
                file = await context.bot.get_file(document.file_id)
                file_path = session.temp_dir / file_name
                await file.download_to_drive(file_path)
                session.add_image(file_path)
                
                await update.message.reply_text(
                    f"✅ Image received: {file_name}\n"
                    f"Total images: {len(session.images)}\n"
                    f"Send /done to create PDF or upload more images."
                )
            else:
                await update.message.reply_text(
                    f"❌ Unsupported format: {file_ext}\n"
                    f"Supported formats: {', '.join(SUPPORTED_IMAGE_FORMATS)}"
                )
        
    except Exception as e:
        logger.error(f"Error collecting images: {e}")
        await update.message.reply_text(
            "❌ Error processing file. Please try again or contact support."
        )
    
    return COLLECTING_IMAGES


async def done_collecting(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Finalize and create PDF"""
    chat_id = update.effective_chat.id
    session = get_session(chat_id)
    
    if not session.images:
        await update.message.reply_text(
            "❌ No images uploaded yet! Please upload at least one image."
        )
        return COLLECTING_IMAGES
    
    await update.message.reply_chat_action(ChatAction.UPLOAD_DOCUMENT)
    
    try:
        # Sort images naturally (1.jpg, 2.jpg, 10.jpg)
        # Check if filenames are numeric
        numeric_pattern = re.compile(r'^\d+')
        has_numeric = any(numeric_pattern.match(img.stem) for img in session.images)
        
        if has_numeric:
            # Natural sort for numeric filenames
            sorted_images = natsorted(session.images, key=lambda x: x.name)
        else:
            # Preserve upload order for non-numeric
            sorted_images = session.images
        
        await update.message.reply_text(
            f"📊 Processing {len(sorted_images)} images...\n"
            f"Creating PDF, please wait..."
        )
        
        # Convert images to RGB (required for PDF)
        rgb_images = []
        for img_path in sorted_images:
            img = Image.open(img_path)
            if img.mode != 'RGB':
                img = img.convert('RGB')
            rgb_path = session.temp_dir / f"rgb_{img_path.name}"
            img.save(rgb_path, 'JPEG')
            rgb_images.append(rgb_path)
        
        # Create PDF
        pdf_path = session.temp_dir / f"converted_{chat_id}.pdf"
        with open(pdf_path, "wb") as f:
            f.write(img2pdf.convert([str(img) for img in rgb_images]))
        
        # Send PDF to user
        with open(pdf_path, "rb") as pdf_file:
            await update.message.reply_document(
                document=pdf_file,
                filename=f"merged_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                caption=f"✅ PDF created successfully!\n📄 {len(sorted_images)} images merged."
            )
        
        await update.message.reply_text(
            "🎉 Done! Your PDF is ready.\n"
            "Use /pdf to convert more images."
        )
        
    except Exception as e:
        logger.error(f"Error creating PDF: {e}")
        await update.message.reply_text(
            "❌ Error creating PDF. Please try again or contact support."
        )
    
    finally:
        clear_session(chat_id)
    
    return ConversationHandler.END


async def img_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start image extraction workflow"""
    chat_id = update.effective_chat.id
    clear_session(chat_id)
    
    await update.message.reply_text(
        "📄 **PDF to Images Converter**\n\n"
        "Please upload your PDF file.\n\n"
        "**Limits:**\n"
        "• Max file size: 20MB\n"
        "• Max pages: 100\n\n"
        "Use /cancel to abort.",
        parse_mode="Markdown"
    )
    
    return WAITING_PDF


async def receive_pdf(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Receive and validate PDF"""
    chat_id = update.effective_chat.id
    session = get_session(chat_id)
    
    if not update.message.document:
        await update.message.reply_text(
            "❌ Please send a PDF file as a document."
        )
        return WAITING_PDF
    
    document = update.message.document
    
    # Check file type
    if document.mime_type != "application/pdf":
        await update.message.reply_text(
            "❌ Invalid file type. Please upload a PDF file."
        )
        return WAITING_PDF
    
    # Check file size
    file_size_mb = document.file_size / (1024 * 1024)
    if file_size_mb > MAX_PDF_SIZE_MB:
        await update.message.reply_text(
            f"❌ File too large! Maximum size is {MAX_PDF_SIZE_MB}MB.\n"
            f"Your file: {file_size_mb:.2f}MB"
        )
        return WAITING_PDF
    
    await update.message.reply_chat_action(ChatAction.TYPING)
    
    try:
        # Download PDF
        file = await context.bot.get_file(document.file_id)
        pdf_path = session.temp_dir / "input.pdf"
        await file.download_to_drive(pdf_path)
        session.pdf_path = pdf_path
        
        # Check page count
        pdf_document = fitz.open(pdf_path)
        page_count = pdf_document.page_count
        pdf_document.close()
        
        if page_count > MAX_PDF_PAGES:
            await update.message.reply_text(
                f"❌ Too many pages! Maximum is {MAX_PDF_PAGES} pages.\n"
                f"Your PDF has {page_count} pages."
            )
            clear_session(chat_id)
            return ConversationHandler.END
        
        # Ask for delivery mode
        keyboard = [
            [
                InlineKeyboardButton("📄 Page-by-page", callback_data="mode_individual"),
                InlineKeyboardButton("📦 ZIP file", callback_data="mode_zip")
            ]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        
        await update.message.reply_text(
            f"✅ PDF received!\n"
            f"📊 Pages: {page_count}\n"
            f"💾 Size: {file_size_mb:.2f}MB\n\n"
            f"How would you like to receive the images?",
            reply_markup=reply_markup
        )
        
        return CHOOSING_MODE
        
    except Exception as e:
        logger.error(f"Error receiving PDF: {e}")
        await update.message.reply_text(
            "❌ Error processing PDF. The file might be corrupted. Please try again."
        )
        clear_session(chat_id)
        return ConversationHandler.END


async def choose_mode(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle mode selection"""
    query = update.callback_query
    await query.answer()
    
    chat_id = update.effective_chat.id
    session = get_session(chat_id)
    
    if not session.pdf_path or not session.pdf_path.exists():
        await query.edit_message_text(
            "❌ Session expired. Please start again with /img"
        )
        clear_session(chat_id)
        return ConversationHandler.END
    
    mode = query.data.split("_")[1]  # "individual" or "zip"
    
    await query.edit_message_text(
        f"⚙️ Processing PDF...\n"
        f"Mode: {'Page-by-page' if mode == 'individual' else 'ZIP file'}"
    )
    
    try:
        # Convert PDF to images
        pdf_document = fitz.open(session.pdf_path)
        images = []
        
        for page_num in range(pdf_document.page_count):
            page = pdf_document[page_num]
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better quality
            
            img_path = session.temp_dir / f"page_{page_num + 1:03d}.png"
            pix.save(str(img_path))
            images.append(img_path)
        
        pdf_document.close()
        
        if mode == "individual":
            # Send images one by one
            await query.message.reply_text(
                f"📤 Sending {len(images)} images...\n"
                f"Please wait..."
            )
            
            for i, img_path in enumerate(images, 1):
                with open(img_path, "rb") as img_file:
                    await query.message.reply_photo(
                        photo=img_file,
                        caption=f"Page {i}/{len(images)}"
                    )
                # Small delay to avoid rate limiting
                await asyncio.sleep(0.5)
            
            await query.message.reply_text(
                f"✅ All {len(images)} images sent!\n"
                f"Use /img to convert more PDFs."
            )
            
        else:  # zip mode
            # Create ZIP file
            zip_path = session.temp_dir / f"pdf_images_{chat_id}.zip"
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                for img_path in images:
                    zipf.write(img_path, img_path.name)
            
            # Send ZIP
            with open(zip_path, "rb") as zip_file:
                await query.message.reply_document(
                    document=zip_file,
                    filename=f"pdf_images_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip",
                    caption=f"✅ ZIP created with {len(images)} images!"
                )
            
            await query.message.reply_text(
                "🎉 Done! Your images are ready.\n"
                "Use /img to convert more PDFs."
            )
        
    except Exception as e:
        logger.error(f"Error converting PDF to images: {e}")
        await query.message.reply_text(
            "❌ Error converting PDF to images. Please try again or contact support."
        )
    
    finally:
        clear_session(chat_id)
    
    return ConversationHandler.END


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Cancel current operation"""
    chat_id = update.effective_chat.id
    clear_session(chat_id)
    
    await update.message.reply_text(
        "❌ Operation cancelled.\n"
        "Use /pdf or /img to start a new conversion."
    )
    
    return ConversationHandler.END


async def timeout_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle conversation timeout"""
    await update.message.reply_text(
        "⏱️ Session timed out due to inactivity.\n"
        "Please start again with /pdf or /img"
    )
    return ConversationHandler.END


def main():
    """Start the bot"""
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN not found in environment variables!")
        print("❌ Error: BOT_TOKEN not found!")
        print("Please create a .env file with your bot token.")
        print("See .env.example for reference.")
        return
    
    # Create temp directory
    TEMP_DIR.mkdir(exist_ok=True)
    
    # Create application (disable job_queue to avoid Python 3.13 weak reference issues)
    application = Application.builder().token(BOT_TOKEN).job_queue(None).build()
    
    # PDF conversion handler
    pdf_conv_handler = ConversationHandler(
        entry_points=[CommandHandler("pdf", pdf_start)],
        states={
            COLLECTING_IMAGES: [
                MessageHandler(filters.PHOTO | filters.Document.ALL, collect_images),
                CommandHandler("done", done_collecting),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        conversation_timeout=SESSION_TIMEOUT_MINUTES * 60,
    )
    
    # Image extraction handler
    img_conv_handler = ConversationHandler(
        entry_points=[CommandHandler("img", img_start)],
        states={
            WAITING_PDF: [
                MessageHandler(filters.Document.PDF, receive_pdf),
            ],
            CHOOSING_MODE: [
                CallbackQueryHandler(choose_mode, pattern="^mode_"),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        conversation_timeout=SESSION_TIMEOUT_MINUTES * 60,
    )
    
    # Add handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(pdf_conv_handler)
    application.add_handler(img_conv_handler)
    
    # Start bot
    logger.info("Bot started successfully!")
    print("🤖 Bot is running...")
    print("Press Ctrl+C to stop.")
    
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
