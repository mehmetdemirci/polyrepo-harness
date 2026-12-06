FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY EventPublisher.sln ./
COPY src/EventPublisher.Domain/EventPublisher.Domain.csproj src/EventPublisher.Domain/
COPY src/EventPublisher.Application/EventPublisher.Application.csproj src/EventPublisher.Application/
COPY src/EventPublisher.Infrastructure/EventPublisher.Infrastructure.csproj src/EventPublisher.Infrastructure/
COPY src/EventPublisher.Worker/EventPublisher.Worker.csproj src/EventPublisher.Worker/
COPY tests/EventPublisher.Tests/EventPublisher.Tests.csproj tests/EventPublisher.Tests/
RUN dotnet restore
COPY . .
RUN dotnet test --no-restore -c Release \
 && dotnet publish src/EventPublisher.Worker/EventPublisher.Worker.csproj --no-restore -c Release -o /app

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /app .
ENV HEALTH_PORT=8090
EXPOSE 8090
USER app
ENTRYPOINT ["dotnet", "EventPublisher.Worker.dll"]
