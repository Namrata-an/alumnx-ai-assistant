// Local PostgreSQL with pgvector, running inside Node. For development only.
import { PGlite } from "@electric-sql/pglite";
import { vector } from "@electric-sql/pglite-pgvector";
import { PGLiteSocketServer } from "@electric-sql/pglite-socket";

const port = Number(process.env.DEVDB_PORT ?? 5433);
const db = await PGlite.create(process.env.DEVDB_DIR ?? "./data", { extensions: { vector } });
const server = new PGLiteSocketServer({ db, port, host: "127.0.0.1", maxConnections: 20 });
await server.start();
console.log(`Local database ready on 127.0.0.1:${port}`);
