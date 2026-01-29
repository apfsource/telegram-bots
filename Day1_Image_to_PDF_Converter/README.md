# ImagePDF Converter Telegram Bot

A production-grade Telegram bot that converts **Images to PDF** and **PDF to Images** with advanced session handling, validation, and user-friendly workflows.

## 🌟 Features

### Images to PDF (`/pdf`)
- ✅ Single or multiple image uploads
- ✅ ZIP file support (auto-extraction of images)
- ✅ Smart sorting (natural numeric order: 1.jpg, 2.jpg, 10.jpg)
- ✅ Non-numeric filenames preserve upload order
- ✅ Session-based collection with `/done` command
- ✅ Automatic cleanup after processing

### PDF to Images (`/img`)
- ✅ Convert any PDF to images
- ✅ Two delivery modes:
  - 📄 **Page-by-page**: Receive images individually
  - 📦 **ZIP file**: All images in one archive
- ✅ File validation (size & page limits)
- ✅ High-quality image extraction (2x resolution)

### Additional Features
- 🔒 Session isolation per user
- ⏱️ 10-minute session timeout with auto-cleanup
- 🛡️ File sanitization for security
- 📝 Comprehensive logging
- ❌ Graceful error handling

## 📋 Requirements

- **Python**: 3.11 or higher
- **Virtual Environment**: Required (no system-wide installations)
- **Telegram Bot Token**: Get from [@BotFather](https://t.me/BotFather)

## 🚀 Setup Guide

### Step 1: Clone or Download

Navigate to your project directory:
```bash
git clone link
cd directory
```

### Step 2: Create Virtual Environment

**IMPORTANT**: Always use a virtual environment!

```bash
# Create virtual environment
python3.11 -m venv venv

# Activate virtual environment
source venv/bin/activate  # Linux/Mac
# OR
venv\Scripts\activate  # Windows
```

You should see `(venv)` in your terminal prompt.

### Step 3: Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

**Dependencies installed:**
- `python-telegram-bot[job-queue]` - Telegram bot framework
- `Pillow` - Image processing
- `img2pdf` - Image to PDF conversion
- `PyMuPDF` - PDF to image conversion
- `python-dotenv` - Environment variables
- `natsort` - Natural sorting

### Step 4: Configure Bot Token

1. **Get your bot token** from [@BotFather](https://t.me/BotFather):
   - Send `/newbot` to BotFather
   - Choose a name and username for your bot
   - Copy the token you receive

2. **Create `.env` file**:
   ```bash
   cp .env.example .env
   ```

3. **Edit `.env`** and add your token:
   ```
   BOT_TOKEN=1234567890:ABCdefGHIjklMNOpqrsTUVwxyz
   ```

### Step 5: Run the Bot

```bash
python bot.py
```

You should see:
```
🤖 Bot is running...
Press Ctrl+C to stop.
```

## 📖 Command Usage

### `/help` - Show Help
Displays all commands with detailed usage instructions.

### `/pdf` - Convert Images to PDF

**Workflow:**
1. Send `/pdf` command
2. Upload images:
   - Single image
   - Multiple images at once
   - ZIP file containing images
3. Send `/done` when finished
4. Receive merged PDF!

**Example:**
```
User: /pdf
Bot: 📸 Image to PDF Converter
     Please upload your images...

User: [uploads image1.jpg]
Bot: ✅ Image 1 received!

User: [uploads image2.jpg]
Bot: ✅ Image 2 received!

User: /done
Bot: 📊 Processing 2 images...
     [Sends merged PDF]
     ✅ PDF created successfully!
```

**ZIP Example:**
```
User: /pdf
Bot: 📸 Image to PDF Converter...

User: [uploads images.zip]
Bot: ✅ Extracted 10 images from ZIP!
     Total images: 10

User: /done
Bot: [Sends merged PDF with 10 pages]
```

### `/img` - Convert PDF to Images

**Workflow:**
1. Send `/img` command
2. Upload PDF file (max 20MB, 100 pages)
3. Choose delivery mode via buttons:
   - 📄 Page-by-page
   - 📦 ZIP file
4. Receive your images!

**Example:**
```
User: /img
Bot: 📄 PDF to Images Converter
     Please upload your PDF file...

User: [uploads document.pdf]
Bot: ✅ PDF received!
     📊 Pages: 15
     💾 Size: 2.5MB
     
     How would you like to receive the images?
     [Page-by-page] [ZIP file]

User: [clicks "ZIP file"]
Bot: ⚙️ Processing PDF...
     [Sends ZIP with 15 images]
     ✅ ZIP created with 15 images!
```

### `/cancel` - Cancel Operation

Abort the current conversion and clear session.

```
User: /pdf
Bot: Please upload your images...

User: /cancel
Bot: ❌ Operation cancelled.
```

## 📊 Limits and Specifications

| Feature | Limit |
|---------|-------|
| **PDF Max Size** | 20 MB |
| **PDF Max Pages** | 100 pages |
| **Session Timeout** | 10 minutes |
| **Supported Image Formats** | JPG, JPEG, PNG, WEBP |
| **Image Sorting** | Natural numeric or upload order |

## 🔧 Project Structure

```
Day1_PDF_Converter/
├── bot.py              # Main bot application
├── requirements.txt    # Python dependencies
├── .env               # Bot token (create this)
├── .env.example       # Template for .env
├── README.md          # This file
├── bot.log            # Auto-generated log file
├── venv/              # Virtual environment
└── temp/              # Temporary files (auto-managed)
    └── {chat_id}/     # Per-user session folders
```

## 🐛 Troubleshooting

### Error: "BOT_TOKEN not found"
- Make sure you created `.env` file
```bash
# Run commands in this project folder
cp env.example .env
```
- Check that `BOT_TOKEN` is set correctly
- No quotes needed around the token

### Error: Module not found
- Activate virtual environment: `source venv/bin/activate`
- Reinstall dependencies: `pip install -r requirements.txt`

### Bot doesn't respond
- Check bot is running
- Verify token is correct
- Check internet connection
- Look at `bot.log` for errors

### Session timeout
- Sessions expire after 10 minutes of inactivity
- Send `/pdf` or `/img` to start a new session

### File upload fails
- Check file size (PDF max 20MB)
- Verify file format (supported: JPG, PNG, WEBP for images)
- For PDFs, check page count (max 100 pages)

## 📝 Logging

The bot logs all activities to:
- **Console** (stdout)
- **File**: `bot.log`

Log format:
```
2026-01-28 21:30:00 - __main__ - INFO - Bot started successfully!
2026-01-28 21:31:15 - __main__ - INFO - Cleaned up session for user 123456789
```

## 🔒 Security Features

- ✅ **File sanitization**: All filenames are sanitized
- ✅ **Environment variables**: Bot token stored in `.env`
- ✅ **Session isolation**: Each user has isolated session
- ✅ **Auto cleanup**: Temporary files removed after processing
- ✅ **Validation**: File type, size, and page count checks

## 🛠️ Development

### Virtual Environment Management

**Activate:**
```bash
source venv/bin/activate
```

**Deactivate:**
```bash
deactivate
```

**Recreate environment:**
```bash
rm -rf venv
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Adding Dependencies

```bash
# Activate venv first
source venv/bin/activate

# Install new package
pip install package_name

# Update requirements.txt
pip freeze > requirements.txt
```

## 📞 Support

For issues or questions:
1. Check `bot.log` for error messages
2. Verify all setup steps completed
3. Ensure virtual environment is activated
4. Check Telegram Bot API status

## 📜 License

This project is created as part of the 100 Days Telegram Bot Challenge.

---

**Built with ❤️ using Python and python-telegram-bot by AI PROJECT FACTORY (APF)**
