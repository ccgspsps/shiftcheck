FROM node:22.16.0-bookworm-slim
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
ENV API=http://control:8000 NEXT_TELEMETRY_DISABLED=1
RUN npx next build
CMD ["npx","next","start","-H","0.0.0.0"]
