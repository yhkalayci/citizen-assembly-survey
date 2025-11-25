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

# Ensure mount point exists and copy built assets to a staging location
RUN mkdir -p /app/dist
COPY --from=build /app/dist /frontend-dist

# On start, refresh the mounted dist volume with latest build output
CMD ["sh", "-c", "rm -rf /app/dist/* && cp -R /frontend-dist/. /app/dist/ && tail -f /dev/null"]
