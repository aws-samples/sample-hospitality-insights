# Hospitality Insights - Frontend

React-based frontend application for Hospitality Insights.

## Tech Stack

- React 18 with TypeScript
- Vite for build tooling
- AWS Amplify for authentication
- React Router for navigation
- Recharts for data visualization
- Vitest for testing

## Setup

1. Install dependencies:
```bash
npm install
```

2. Configure environment variables:
```bash
cp .env.example .env
```

Edit `.env` and add your AWS configuration:
- `VITE_USER_POOL_ID`: Cognito User Pool ID
- `VITE_USER_POOL_CLIENT_ID`: Cognito User Pool Client ID
- `VITE_AWS_REGION`: AWS Region (default: us-east-1)
- `VITE_API_ENDPOINT`: API Gateway endpoint URL

## Development

Start the development server:
```bash
npm run dev
```

The application will be available at `http://localhost:3000`

## Testing

Run tests:
```bash
npm test
```

Run tests in watch mode:
```bash
npm run test:watch
```

Run tests with UI:
```bash
npm run test:ui
```

## Building

Build for production:
```bash
npm run build
```

The build output will be in the `dist/` directory.

Preview production build:
```bash
npm run preview
```

## Deployment

The frontend is deployed to S3 and served via CloudFront. To deploy:

1. Build the application:
```bash
npm run build
```

2. Sync to S3 bucket:
```bash
aws s3 sync dist/ s3://{ProjectName}-frontend-dev/ --delete
```

3. Invalidate CloudFront cache:
```bash
aws cloudfront create-invalidation --distribution-id YOUR_DISTRIBUTION_ID --paths "/*"
```

## Features

### Authentication
- Login with Cognito credentials
- Automatic session management
- Role-based access control

### Dashboard
- Real-time sentiment metrics by platform
- Auto-refresh every 30-60 seconds
- Recent alerts display
- Trending topics

### Historical Trends
- Time period selection (24h, 7d, 30d, 90d)
- Sentiment trend visualization
- Filtering by platform, sentiment type, keywords
- Data export functionality

### Alerts
- Alert history with filtering
- Alert details and sample posts
- Status tracking

## Project Structure

```
frontend/
├── src/
│   ├── components/       # Reusable components
│   │   ├── Auth/        # Authentication components
│   │   └── Layout/      # Layout components
│   ├── pages/           # Page components
│   ├── services/        # API services
│   ├── types/           # TypeScript type definitions
│   ├── test/            # Test setup
│   ├── App.tsx          # Main app component
│   ├── main.tsx         # Entry point
│   └── aws-config.ts    # AWS Amplify configuration
├── index.html           # HTML template
├── package.json         # Dependencies
├── tsconfig.json        # TypeScript configuration
├── vite.config.ts       # Vite configuration
└── README.md           # This file
```

## Performance

The application is optimized for performance:
- API responses cached for 30 seconds
- Code splitting with React.lazy
- Optimized bundle size
- CloudFront CDN for fast delivery

Target: Dashboard loads within 3 seconds
