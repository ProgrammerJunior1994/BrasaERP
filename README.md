# Pixel Perfect Scene

Implement exactly the screenshot and nothing else

This project was built with [Lovable](https://lovable.dev).

## Build with Lovable

Continue developing this project in the [Lovable editor](https://lovable.dev/projects/9a6cad89-a806-4fec-b40b-08f60d333fdd).

- **Ship faster**: describe what you want to build and Lovable handles the code.
- **Stay in sync**: every change made in Lovable is committed straight to this repository.
- **Full ownership**: this code is yours. Push to `main` on GitHub and your changes sync back into Lovable, ready for your next prompt.

## Development

Prefer working locally? You need Node.js and npm — [install with nvm](https://github.com/nvm-sh/nvm#installing-and-updating).
The frontend uses React with JavaScript/JSX and Vite.

```sh
git clone <this-repository-url>
cd <repository-name>
npm i
npm run dev
```

## Deployment

`npm run build` creates the static SPA in `dist/`. See
[docs/deployment-amplify.md](docs/deployment-amplify.md) for S3/CloudFront or
Amplify deployment and PostgreSQL API configuration.

## Backend

FastAPI and PostgreSQL for authentication, orders, payments, inventory and
clients are documented in [backend/README.md](backend/README.md).
