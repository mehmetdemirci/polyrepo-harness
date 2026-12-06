FROM node:26-alpine
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev
COPY src ./src
ENV PORT=8101
EXPOSE 8101
USER node
CMD ["node", "src/main.js"]
