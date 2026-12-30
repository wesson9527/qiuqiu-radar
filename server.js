import { Server } from "@modelcontextprotocol/sdk/server/index.js";
import { StdioServerTransport } from "@modelcontextprotocol/sdk/server/stdio.js";
import {
  ListToolsRequestSchema,
  CallToolRequestSchema,
  ReadResourceRequestSchema,
  ListResourcesRequestSchema,
} from "@modelcontextprotocol/sdk/types.js";
import { readFileSync } from "node:fs";
import { execFile } from "node:child_process";
import { promisify } from "node:util";
const uri = "ui://qiuqiu-radar/desk.html",
  mimeType = "text/html;profile=mcp-app",
  version = "3.0.0";
const resource = {
  uri,
  mimeType,
  name: "球球雷达",
  _meta: { ui: { prefersBorder: false } },
};
const server = new Server(
  { name: "qiuqiu-radar", version },
  { capabilities: { resources: {}, tools: {} } },
);
const inputSchema = {
  type: "object",
  properties: {},
  additionalProperties: false,
};
const annotations = {
  readOnlyHint: true,
  destructiveHint: false,
  idempotentHint: true,
  openWorldHint: false,
};
server.setRequestHandler(ListResourcesRequestSchema, async () => ({
  resources: [resource],
}));
server.setRequestHandler(ReadResourceRequestSchema, async ({ params }) => {
  if (params.uri !== uri) throw Error("Unknown resource");
  return {
    contents: [{ ...resource, text: readFileSync("dist/app.html", "utf8") }],
  };
});
server.setRequestHandler(ListToolsRequestSchema, async () => ({
  tools: [
    {
      name: "open_qiuqiu_radar",
      title: "球球雷达",
      description:
        "打开球球雷达面板，查看 BSC、Base、X Layer 的 发射台、聪明钱、地址池和共振。",
      inputSchema,
      annotations,
      _meta: {
        ui: { resourceUri: uri },
        "com.google.antigravity/ui": {
          entrypoints: [
            { type: "aux_pane", title: "球球雷达" },
            { type: "global", title: "球球雷达" },
          ],
        },
      },
    },
    {
      name: "refresh_qiuqiu_radar",
      description: "读取三链雷达快照",
      inputSchema,
      annotations,
      _meta: { ui: { visibility: ["app"] } },
    },
    {
      name: "save_qiuqiu_policy",
      description: "保存聪明钱筛选与提醒条件",
      inputSchema: {
        type: "object",
        required: ["policy"],
        additionalProperties: false,
        properties: {
          policy: {
            type: "object",
            required: ["cap", "age", "amount", "buyers", "sold", "version"],
            properties: Object.fromEntries(
              ["cap", "age", "amount", "buyers", "sold", "version"].map((k) => [
                k,
                { type: "integer" },
              ]),
            ),
          },
        },
      },
      annotations: { readOnlyHint: false, openWorldHint: false },
      _meta: { ui: { visibility: ["app"] } },
    },
    {
      name: "save_qiuqiu_watch",
      description: "保存自选地址与集中买入规则",
      inputSchema: {
        type: "object",
        additionalProperties: false,
        required: ["lines", "seconds", "count", "version"],
        properties: {
          pool: {
            type: "string",
            enum: ["自选地址", "早鸟组", "同题材快打组"],
          },
          lines: { type: "string", maxLength: 4000 },
          seconds: { type: "integer", minimum: 30, maximum: 900 },
          count: { type: "integer", minimum: 2, maximum: 20 },
          version: { type: "integer" },
        },
      },
      annotations: {
        readOnlyHint: false,
        destructiveHint: true,
        idempotentHint: false,
        openWorldHint: true,
      },
      _meta: { ui: { visibility: ["app"] } },
    },
  ],
}));
async function pull(body) {
  const path = body ? "/watch" : "/data";
  const json = body ? JSON.stringify(body) : null;
  let res;
  try {
    res = await fetch("http://127.0.0.1:18766" + path, {
      redirect: "error",
      signal: AbortSignal.timeout(6500),
      method: body ? "POST" : "GET",
      headers: { "X-Radar": "1", "Content-Type": "application/json" },
      body: json,
    });
  } catch {
    const host = process.env.QIUQIU_SSH;
    if (!host || !/^[\w][\w.@-]*$/.test(host)) throw Error();
    const cmd =
      "curl -fsS --max-time 6 " +
      (body
        ? '-H "X-Radar: 1" -H "Content-Type: application/json" --data-binary @- '
        : "") +
      "http://127.0.0.1:8766" +
      path;
    return new Promise((resolve, reject) => {
      const p = execFile(
        "ssh",
        ["-T", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", host, cmd],
        { timeout: 16000, maxBuffer: 4000000 },
        (err, out) => {
          try {
            if (err) throw err;
            resolve(JSON.parse(out));
          } catch {
            reject(Error());
          }
        },
      );
      p.stdin.on("error", () => {});
      p.stdin.end(json || "");
    });
  }
  if (!res.ok) throw Error();
  return res.json();
}
server.setRequestHandler(CallToolRequestSchema, async ({ params }) => {
  try {
    if (params.name === "open_qiuqiu_radar")
      return {
        content: [
          {
            type: "text",
            text: "球球雷达 · OKX Onchain OS · BSC / Base / X Layer",
          },
        ],
      };
    if (
      ![
        "refresh_qiuqiu_radar",
        "save_qiuqiu_policy",
        "save_qiuqiu_watch",
      ].includes(params.name)
    )
      throw Error();
    const data = await pull(
      params.name !== "refresh_qiuqiu_radar" ? params.arguments : null,
    );
    return {
      content: [{ type: "text", text: data.ok ? "已保存" : "已更新" }],
      structuredContent: data,
    };
  } catch {
    return {
      isError: true,
      content: [{ type: "text", text: "请检查连接、地址格式和规则版本。" }],
    };
  }
});
server.connect(new StdioServerTransport());
