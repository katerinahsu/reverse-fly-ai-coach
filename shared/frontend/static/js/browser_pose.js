// The camera and MediaPipe run locally. Only coordinate samples go to Python.
const ASSET_ROOT = "/static/vendor/browser-pose";
const CONNECTIONS = [[11,12],[11,13],[13,15],[12,14],[14,16],[11,23],
    [12,24],[23,24],[23,25],[24,26],[25,27],[26,28]];

export async function createBrowserPose() {
    const {FilesetResolver, PoseLandmarker} =
        await import(ASSET_ROOT + "/vision_bundle.mjs");
    const fileset = await FilesetResolver.forVisionTasks(ASSET_ROOT + "/wasm");
    const options = delegate => ({
        baseOptions: {modelAssetPath: ASSET_ROOT + "/model.task", delegate},
        runningMode: "VIDEO",
        numPoses: 1,
        minPoseDetectionConfidence: 0.5,
        minPosePresenceConfidence: 0.5,
        minTrackingConfidence: 0.5
    });
    let model;
    try {
        model = await PoseLandmarker.createFromOptions(fileset, options("GPU"));
    } catch (error) {
        console.warn("GPU 辨識無法初始化，改用瀏覽器 CPU", error);
        model = await PoseLandmarker.createFromOptions(fileset, options("CPU"));
    }
    return new BrowserPose(model);
}

function copyPoints(points) {
    if (!points || points.length !== 33) return [];
    return points.map(p => ({
        x: p.x, y: p.y, z: p.z, visibility: p.visibility ?? 0
    }));
}

class BrowserPose {
    constructor(model) {
        this.model = model;
        this.latest = null;
        this.frameId = 0;
        this.lastTimestamp = -1;
        this.lastPresented = -1;
        this.closed = false;
        this.callback = null;
    }

    start(video, canvas, onError, onSample = () => {}) {
        this.video = video;
        this.canvas = canvas;
        this.origin = performance.now();
        this.onError = onError;
        this.onSample = onSample;
        canvas.hidden = false;
        this.schedule();
    }

    schedule() {
        if (this.closed) return;
        if (typeof this.video.requestVideoFrameCallback === "function") {
            this.nativeCallback = true;
            this.callback = this.video.requestVideoFrameCallback((now, meta) => {
                this.callback = null;
                this.capture(now, meta.presentedFrames);
            });
        } else {
            this.nativeCallback = false;
            this.callback = requestAnimationFrame(now => {
                this.callback = null;
                const count = this.video.getVideoPlaybackQuality?.().totalVideoFrames;
                this.capture(now, count > 0 ? count : this.video.currentTime);
            });
        }
    }

    capture(now, presented) {
        if (this.closed) return;
        try {
            const timestamp = Math.round(now - this.origin);
            if (this.video.readyState >= 2 && presented !== this.lastPresented &&
                    timestamp - this.lastTimestamp >= 65) {
                this.lastPresented = presented;
                this.lastTimestamp = timestamp;
                const result = this.model.detectForVideo(this.video, timestamp);
                const points = copyPoints(result.landmarks?.[0]);
                const world = points.length ? copyPoints(result.worldLandmarks?.[0]) : [];
                this.latest = {
                    capturedAt: now,
                    payload: {
                        frame_id: this.frameId++,
                        timestamp_ms: timestamp,
                        image_width: this.video.videoWidth,
                        image_height: this.video.videoHeight,
                        landmarks: points,
                        world_landmarks: world
                    }
                };
                this.draw(points);
                this.onSample(this.latest);
            }
            this.schedule();
        } catch (error) {
            this.onError(error);
        }
    }

    draw(points) {
        const canvas = this.canvas;
        const w = this.video.videoWidth, h = this.video.videoHeight;
        if (canvas.width !== w) canvas.width = w;
        if (canvas.height !== h) canvas.height = h;
        const ctx = canvas.getContext("2d");
        ctx.clearRect(0, 0, w, h);
        const valid = p => p && p.visibility >= 0.7 &&
            Number.isFinite(p.x) && Number.isFinite(p.y) &&
            p.x >= 0 && p.x <= 1 && p.y >= 0 && p.y <= 1;
        ctx.strokeStyle = "#46e7ac";
        ctx.lineWidth = Math.max(2, w / 250);
        for (const [a,b] of CONNECTIONS) {
            if (!valid(points[a]) || !valid(points[b])) continue;
            ctx.beginPath();
            ctx.moveTo(points[a].x*w, points[a].y*h);
            ctx.lineTo(points[b].x*w, points[b].y*h);
            ctx.stroke();
        }
        ctx.fillStyle = "#fff";
        for (const i of new Set(CONNECTIONS.flat())) {
            if (!valid(points[i])) continue;
            ctx.beginPath();
            ctx.arc(points[i].x*w, points[i].y*h, Math.max(2,w/170), 0, 2*Math.PI);
            ctx.fill();
        }
    }

    close() {
        this.closed = true;
        if (this.callback !== null) {
            if (this.nativeCallback) this.video.cancelVideoFrameCallback(this.callback);
            else cancelAnimationFrame(this.callback);
        }
        if (this.canvas) {
            this.canvas.hidden = true;
            this.canvas.width = this.canvas.height = 0;
        }
        this.latest = null;
        try { this.model.close(); } catch (error) { console.warn(error); }
    }
}
