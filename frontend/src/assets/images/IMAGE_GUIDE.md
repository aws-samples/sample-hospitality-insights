# Image Assets Guide

Place your images in this directory with the following specifications:

## Required Images

### 1. Hero Background Image
- **Filename**: `hero-bg.jpg`
- **Size**: 1920x1080px (Full HD)
- **Format**: JPG or PNG
- **Content**: Modern hospitality/hotel imagery (lobby, reception, or guest services)
- **Style**: Professional, bright, welcoming
- **Note**: Image will have a purple gradient overlay, so choose an image that works well with overlay

### 2. Feature Images (Optional)
If you want to replace the SVG icons with actual images:

- **real-time-monitoring.png** - 400x300px
  - Dashboard or live monitoring visualization
  
- **sentiment-analysis.png** - 400x300px
  - AI/analytics visualization or emotion indicators
  
- **alerts-system.png** - 400x300px
  - Notification or alert interface
  
- **insights-report.png** - 400x300px
  - Analytics report or data visualization

### 3. Logo (Optional)
- **Filename**: `logo.png`
- **Size**: 200x60px
- **Format**: PNG with transparent background
- **Content**: Your brand logo

## Image Optimization Tips

1. Compress images before uploading (use tools like TinyPNG or ImageOptim)
2. Use WebP format for better performance (with JPG/PNG fallback)
3. Ensure images are high quality but optimized for web
4. Test images with the purple gradient overlay to ensure good contrast

## Current Setup

The home page currently uses:
- SVG icons for features (no images needed)
- CSS gradient for hero background (can be replaced with `hero-bg.jpg`)
- Text-based logo in navigation (can be replaced with `logo.png`)

## How to Add Images

1. Place images in this directory: `frontend/src/assets/images/`
2. Images are automatically referenced in `Home.tsx` and `Home.css`
3. Rebuild the frontend: `npm run build`
4. Deploy: `./deploy.sh`

## Fallback Behavior

If images are not provided:
- Hero section uses CSS gradient background
- Features use SVG icons
- Logo displays as text
