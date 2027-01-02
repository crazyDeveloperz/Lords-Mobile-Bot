FROM debian:bookworm-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends gcc libc6-dev cmake make
COPY client /src
RUN cmake -S /src -B /src/build && cmake --build /src/build

FROM python:3.12-slim-bookworm
RUN pip install --no-cache-dir 'pymongo>=4.9,<5'
WORKDIR /app
COPY --from=build /src/build/client .
COPY bot.py ui.py ./
CMD ["python", "-u", "bot.py"]
