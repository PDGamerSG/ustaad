import { compose } from "./stack";

export default function teardown() {
  compose("down", "--volumes");
}
