# Deployment Guide: Render.com

This guide walks you through deploying the Digital Signature Flask application to Render.com.

## Prerequisites

- A [Render.com](https://render.com) account (free tier available)
- Your code pushed to a Git repository (GitHub, GitLab, or Bitbucket)

## Step 1: Push Code to Git Repository

Make sure all files are committed and pushed to your Git repository:

```bash
git add .
git commit -m "Prepare for Render.com deployment"
git push origin main
```

## Step 2: Create New Web Service on Render

1. Log in to [Render.com](https://dashboard.render.com/)
2. Click **"New +"** button → Select **"Web Service"**
3. Connect your Git repository
4. Select the repository containing this application

## Step 3: Configure Web Service

Fill in the following settings:

| Field | Value |
|-------|-------|
| **Name** | `digital-signature-app` (or your preferred name) |
| **Region** | Choose closest to your users |
| **Branch** | `main` (or your default branch) |
| **Root Directory** | Leave empty (or specify if app is in subdirectory) |
| **Runtime** | `Python 3` |
| **Build Command** | `pip install -r requirements.txt` |
| **Start Command** | `gunicorn app:app` |

## Step 4: Set Environment Variables

Click **"Advanced"** and add these environment variables:

### Required Variables

| Key | Value | Notes |
|-----|-------|-------|
| `FLASK_SECRET_KEY` | (Generate random string) | Used for session encryption |
| `ENCRYPTION_KEY` | (32-character string) | **MUST be exactly 32 characters** |
| `FLASK_ENV` | `production` | Disables debug mode |

### Generating Secure Keys

**For FLASK_SECRET_KEY** (any length):
```python
python -c "import secrets; print(secrets.token_hex(32))"
```

**For ENCRYPTION_KEY** (exactly 32 characters):
```python
python -c "import secrets; print(secrets.token_urlsafe(24)[:32])"
```

> [!IMPORTANT]
> **Save your ENCRYPTION_KEY securely!** If you lose it, you won't be able to decrypt previously uploaded private keys.

## Step 5: Deploy

1. Click **"Create Web Service"**
2. Render will automatically:
   - Install dependencies from `requirements.txt`
   - Start the application using Gunicorn
   - Assign a public URL (e.g., `https://digital-signature-app.onrender.com`)

## Step 6: Verify Deployment

Once deployment completes:

1. Visit your app URL
2. Test the health check endpoint: `https://your-app.onrender.com/health`
3. Upload a test `.pem` private key
4. Generate a signature to verify functionality

## Important Notes

### 🔒 Security Considerations

- **Never commit** `.env` files or hardcoded secrets to Git
- **Rotate keys** periodically for enhanced security
- The `uploaded_keys/` directory is excluded from Git (see `.gitignore`)

### 💾 Data Persistence

> [!WARNING]
> **Render Free Tier Limitation**: The free tier may spin down after inactivity and restart, which will:
> - Clear the `uploaded_keys/` directory
> - Reset all sessions
> 
> For production use, consider:
> - Upgrading to a paid plan with persistent disk
> - Using external storage (AWS S3, Google Cloud Storage)
> - Implementing a database for key management

### 🔄 Auto-Deploy

Render automatically redeploys when you push to your Git repository's main branch.

## Troubleshooting

### Build Fails

- Check that `requirements.txt` is in the root directory
- Verify Python version compatibility (3.11+ recommended)

### Application Crashes

- Check logs in Render dashboard
- Verify all environment variables are set correctly
- Ensure `ENCRYPTION_KEY` is exactly 32 characters

### Upload Directory Issues

- The app creates `uploaded_keys/` automatically
- On free tier, this directory is ephemeral (resets on restart)

## Local Development

To run locally with production-like settings:

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables (Linux/Mac)
export FLASK_SECRET_KEY="your-secret-key"
export ENCRYPTION_KEY="your-32-character-key-here!!!!"
export FLASK_ENV="development"

# Set environment variables (Windows PowerShell)
$env:FLASK_SECRET_KEY="your-secret-key"
$env:ENCRYPTION_KEY="your-32-character-key-here!!!!"
$env:FLASK_ENV="development"

# Run with Gunicorn (production server)
gunicorn app:app

# OR run with Flask development server
python app.py
```

## Support

For Render.com specific issues, consult:
- [Render Documentation](https://render.com/docs)
- [Render Community Forum](https://community.render.com/)
