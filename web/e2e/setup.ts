import { compose } from "./stack";

export default function setup() {
  compose("down", "--volumes");
  compose("up", "--detach", "--build", "--wait");
}
