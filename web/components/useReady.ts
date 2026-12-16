"use client";
import {useSyncExternalStore} from "react";

// The server sends disabled controls. Enable them when React can handle the first input.
const subscribe = () => () => {};
const client = () => true;
const server = () => false;
export function useReady() {
  return useSyncExternalStore(subscribe, client, server);
}
