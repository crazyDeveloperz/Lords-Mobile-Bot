FROM debian:bookworm-slim AS build
RUN apt-get update && apt-get install -y --no-install-recommends git gcc libc6-dev cmake make ca-certificates python3
RUN git clone https://github.com/halloweeks/lords-mobile-bot /src && git -C /src checkout 7edf561bae136e918d7d2c0322b780a249da1ed8
# Large server packets ke liye 64 KB buffer
RUN sed -i 's/uint8_t buffer\[4096\];/uint8_t buffer[65536];/' /src/include/connection.h \
 && sed -i '0,/uint8_t data\[4096\];/s//uint8_t data[65536];/' /src/include/connection.h \
 && sed -i 's/#define BUFFER_SIZE 4096/#define BUFFER_SIZE 65536/' /src/src/main.c
# 14D shield bhi track ho
RUN sed -i 's/item_id == SHIELD_7D) {/item_id == SHIELD_7D || item_id == SHIELD_14D) {/' /src/src/protocol.c
COPY shield.c /src/src/
COPY patch.py /tmp/
RUN python3 /tmp/patch.py && cmake -S /src -B /src/build && cmake --build /src/build

FROM python:3.12-slim-bookworm
RUN pip install --no-cache-dir 'pymongo>=4.9,<5'
WORKDIR /app
COPY --from=build /src/build/client .
COPY bot.py ui.py ./
CMD ["python", "-u", "bot.py"]
