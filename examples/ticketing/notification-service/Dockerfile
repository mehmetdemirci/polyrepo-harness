# One repo, two images: --target api (read API, port 8081) or --target worker (booking.created consumer).
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY NotificationService.sln ./
COPY src/NotificationService.Domain/NotificationService.Domain.csproj src/NotificationService.Domain/
COPY src/NotificationService.Application/NotificationService.Application.csproj src/NotificationService.Application/
COPY src/NotificationService.Infrastructure/NotificationService.Infrastructure.csproj src/NotificationService.Infrastructure/
COPY src/NotificationService.Api/NotificationService.Api.csproj src/NotificationService.Api/
COPY src/NotificationService.Worker/NotificationService.Worker.csproj src/NotificationService.Worker/
COPY tests/NotificationService.Tests/NotificationService.Tests.csproj tests/NotificationService.Tests/
RUN dotnet restore
COPY . .
RUN dotnet test --no-restore -c Release \
 && dotnet publish src/NotificationService.Api/NotificationService.Api.csproj --no-restore -c Release -o /out/api \
 && dotnet publish src/NotificationService.Worker/NotificationService.Worker.csproj --no-restore -c Release -o /out/worker

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS api
WORKDIR /app
COPY --from=build /out/api .
ENV PORT=8081
EXPOSE 8081
USER app
ENTRYPOINT ["dotnet", "NotificationService.Api.dll"]

FROM mcr.microsoft.com/dotnet/runtime:10.0 AS worker
WORKDIR /app
COPY --from=build /out/worker .
USER app
ENTRYPOINT ["dotnet", "NotificationService.Worker.dll"]
