"""Answers phones at one address, whether they use http:// or https://.

Phones like to fill in http://, which a secure server would answer with an error
nobody understands. So this looks at the first byte: secure connections are passed
on unchanged, and others are sent to the https:// address.
"""

import asyncio

# Every secure connection starts with this byte
TLS_HANDSHAKE = b"\x16"
PATIENCE = 10


async def copy(reader, writer) -> None:
    try:
        while data := await reader.read(65536):
            writer.write(data)
            await writer.drain()
    except OSError:
        # Phones drop connections all the time
        pass
    finally:
        writer.close()


async def redirect(reader, writer, address: str) -> None:
    request = await reader.readuntil(b"\r\n\r\n")
    # The first byte was already read: "ET /help/ HTTP/1.1"
    path = request.split(b" ", 2)[1].decode("ascii")

    if not path.startswith("/") or not path.isprintable():
        path = "/"

    writer.write(
        f"HTTP/1.1 307 Temporary Redirect\r\nLocation: {address}{path}\r\n"
        "Content-Length: 0\r\nConnection: close\r\n\r\n".encode()
    )
    await writer.drain()


async def open_doorway(port: int, inside_port: int, address: str, greet):
    """Listen on port, for the secure server on inside_port.

    greet is called with the network address of each new device.
    """

    seen = set()

    async def answer(reader, writer):
        try:
            visitor = writer.get_extra_info("peername")[0]

            if visitor not in seen:
                seen.add(visitor)
                greet(visitor)

            first = await asyncio.wait_for(reader.read(1), PATIENCE)

            if first == TLS_HANDSHAKE:
                inside_reader, inside_writer = await asyncio.open_connection(
                    "127.0.0.1", inside_port
                )
                inside_writer.write(first)
                await asyncio.gather(
                    copy(reader, inside_writer), copy(inside_reader, writer)
                )
            elif first:
                await asyncio.wait_for(redirect(reader, writer, address), PATIENCE)
        except (OSError, TimeoutError, ValueError, IndexError,
                asyncio.IncompleteReadError, asyncio.LimitOverrunError):
            # Not a browser, or it went away
            pass
        finally:
            writer.close()

    return await asyncio.start_server(answer, "0.0.0.0", port)
