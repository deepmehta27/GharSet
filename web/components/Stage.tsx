"use client";

import { useEffect, useRef } from "react";

import type { Scene, Stage as Stage3D } from "@/lib/stage";

/** The 3D house behind the page. If the browser can't draw it, everything else still works. */
export function Stage({ scene }: { scene: Scene }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const stage = useRef<Stage3D | null>(null);
  const latest = useRef(scene);

  useEffect(() => {
    let gone = false;
    import("@/lib/stage")
      .then(({ createStage }) => {
        if (gone || !canvas.current) return;
        stage.current = createStage(canvas.current);
        stage.current.show(latest.current);
      })
      .catch(() => console.warn("The 3D house could not start."));
    return () => {
      gone = true;
      stage.current?.dispose();
      stage.current = null;
    };
  }, []);

  useEffect(() => {
    latest.current = scene;
    stage.current?.show(scene);
  }, [scene]);

  return <canvas ref={canvas} className="stage" aria-hidden="true" />;
}
