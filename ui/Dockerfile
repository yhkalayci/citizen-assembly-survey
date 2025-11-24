# Build Stage
FROM node:18-alpine as build

WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .
RUN npm run build

# Final Stage - Store the artifacts
FROM alpine:latest

WORKDIR /app

# Copy built assets from build stage
COPY --from=build /app/dist /app/dist

# Keep the container running so the volume remains available (if needed by some setups, though named volumes persist)
CMD ["tail", "-f", "/dev/null"]
