import { execFileSync } from "node:child_process";
import { resolve } from "node:path";

/** The whole product in containers with other names, ports and data than the normal ones. */
export function compose(...args: string[]) {
  execFileSync("docker", ["compose", "-p", "ustaad-e2e", "--env-file", "/dev/null", ...args], {
    cwd: resolve(__dirname, "../.."),
    stdio: ["ignore", "ignore", "inherit"],
    env: {
      ...process.env,
      COMPOSE_PROGRESS: "quiet",
      WEB_PORT: "3100",
      API_PORT: "8100",
      NEO4J_HTTP_PORT: "7574",
      NEO4J_BOLT_PORT: "7787",
    },
  });
}
