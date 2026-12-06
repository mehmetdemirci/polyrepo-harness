FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY BookingApi.sln ./
COPY src/BookingApi.Api/BookingApi.Api.csproj src/BookingApi.Api/
COPY src/BookingApi.Domain/BookingApi.Domain.csproj src/BookingApi.Domain/
COPY src/BookingApi.Application/BookingApi.Application.csproj src/BookingApi.Application/
COPY src/BookingApi.Infrastructure/BookingApi.Infrastructure.csproj src/BookingApi.Infrastructure/
COPY tests/BookingApi.Tests/BookingApi.Tests.csproj tests/BookingApi.Tests/
RUN dotnet restore
COPY . .
RUN dotnet test --no-restore -c Release \
 && dotnet publish src/BookingApi.Api/BookingApi.Api.csproj --no-restore -c Release -o /app

FROM mcr.microsoft.com/dotnet/aspnet:10.0
WORKDIR /app
COPY --from=build /app .
ENV PORT=8001
EXPOSE 8001
USER app
ENTRYPOINT ["dotnet", "BookingApi.Api.dll"]
