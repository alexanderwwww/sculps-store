// Creates the Mysterious Archive chat tables (scripts/ma-chats.sql). Safe to run again.
import { readFileSync } from "node:fs";
import { neon } from "@neondatabase/serverless";
const sql = neon(process.env.DATABASE_URL);
const text = readFileSync(new URL("./ma-chats.sql", import.meta.url), "utf8").replace(/^\s*--.*$/gm, "").replace(/--[^\n]*/g, "");
for (const stmt of text.split(";").map((s) => s.trim()).filter(Boolean)) await sql.query(stmt);
const t = await sql`select table_name from information_schema.tables where table_name in ('ma_chats','ma_chat_push') order by 1`;
console.log("tables:", t.map((r) => r.table_name).join(", "));
