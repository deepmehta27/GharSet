FROM node:26-alpine AS build
WORKDIR /srv
ENV NEXT_TELEMETRY_DISABLED=1 NEXT_OUTPUT=standalone
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:26-alpine
WORKDIR /srv
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=3000
COPY --from=build /srv/.next/standalone ./
COPY --from=build /srv/.next/static .next/static
COPY --from=build /srv/public public
# Not root, so a break-in can't change the program.
USER node
EXPOSE 3000
CMD ["node", "server.js"]
