# Architecture

Hubble is a web application with a React client, a FastAPI server, and a relational database. The client sends HTTP requests for standard actions (auth, profiles, communities, posts, feed). The FastAPI server validates requests, applies business rules, and reads/writes data through SQLAlchemy. SQLite is used in development and PostgreSQL in production.

For real-time chat, the client opens a persistent WebSocket connection to the FastAPI server. When a user sends a message, the server authenticates the connection, persists the message to the database, and broadcasts it to other connected clients in the same channel or conversation.

## Request Flow (ASCII)

```text
                    HTTP (REST API)
  +-----------+  --------------------->  +-------------------+        +----------------------+
  |  React    |  <---------------------  |  FastAPI server   | <----> |  Database            |
  |  client   |     JSON responses       |  (API + services) |  ORM   |  (SQLite / Postgres) |
  +-----------+                          +-------------------+        +----------------------+
        ^                                          ^
        |                                          |
        |        WebSocket (real-time messages)    |
        +------------------------------------------+
                 connect / send / receive events
```

## WebSocket Path
1. Client authenticates and opens a WebSocket connection to the server.
2. Server verifies the user and subscribes the connection to the relevant channel/conversation.
3. Client sends a message event over the socket.
4. Server validates, stores the message in the database, and broadcasts it to connected members.
5. Connected clients receive the event and update the UI in real time.
