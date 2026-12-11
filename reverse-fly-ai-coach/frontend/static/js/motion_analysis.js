
(() => {

    // ==============================
    // 1. 動作品質判斷參數
    // ==============================

    const CONFIG = Object.freeze({

        countRatio: 0.20,

        qualityRatio: 0.75,

        torsoRange: 15,

        elbowMin: 120,

        elbowMax: 175,

        minDuration: 1.5,

        holdSeconds: 0.15,

        maxGap: 0.5,

        minFeatureRatio: 0.8

    });


    // ==============================
    // 2. 錯誤動作名稱
    // ==============================

    const LABELS = Object.freeze({

        low_raise: "手臂抬舉幅度不足",

        unstable_torso: "軀幹不穩定",

        elbow_angle: "手肘角度不適當",

        too_fast: "動作速度過快"

    });


    // ==============================
    // 3. 動作品質分析
    // ==============================

    class MotionAnalyzer {

        constructor() {

            this.reset();

        }


        reset() {

            this.phase = "seek_low";

            this.lowSince = null;

            this.lastLow = null;

            this.lastTime = null;

            this.samples = [];

            this.returnSince = null;

            this.aboveCount = 0;

        }


        // ==========================
        // 4. 更新每張影格的動作資訊
        // ==========================

        update(frame, baseline, peak) {

            const t = frame.timestamp;

            const angle = frame.arm_angle;

            const range = peak - baseline;


            // 確認資料有效

            if (

                frame.usable !== true

                || ![t, angle, baseline, peak]
                    .every(Number.isFinite)

                || range <= 0

            ) {

                this.reset();

                return null;
            }


            // 追蹤中斷時重新開始動作辨識

            if (

                this.lastTime !== null

                && (

                    t <= this.lastTime

                    || t - this.lastTime > CONFIG.maxGap

                )

            ) {

                this.reset();
            }

            this.lastTime = t;


            // 起始角度容許範圍

            const tolerance = Math.min(
                15,
                Math.max(8, range * 0.25)
            );


            // 最低動作計數門檻

            const countAngle = baseline + Math.max(
                8,
                range * CONFIG.countRatio,
                tolerance + 2
            );


            const atLow =

                Math.abs(angle - baseline) <= tolerance;


            // ======================
            // 階段一：確認起始姿勢
            // ======================

            if (this.phase === "seek_low") {

                if (!atLow) {

                    this.lowSince = null;

                    return null;
                }


                if (this.lowSince === null) {

                    this.lowSince = t;
                }


                if (

                    t - this.lowSince
                    >= CONFIG.holdSeconds

                ) {

                    this.phase = "ready";

                    this.lastLow = frame;

                }

                return null;
            }


            // ======================
            // 階段二：等待抬舉
            // ======================

            if (this.phase === "ready") {

                if (atLow) {

                    this.lastLow = frame;

                    return null;
                }


                if (angle < baseline - tolerance) {

                    this.reset();

                    return null;
                }


                this.phase = "moving";

                this.samples = [
                    this.lastLow,
                    frame
                ];

                this.aboveCount =

                    angle >= countAngle ? 1 : 0;

                this.returnSince = null;

                return null;
            }


            // ======================
            // 階段三：分析完整動作
            // ======================

            if (this.phase === "moving") {


                // 確認是否回到起始姿勢

                if (atLow) {

                    if (this.returnSince === null) {

                        this.returnSince = t;

                        this.samples.push(frame);

                    }


                    if (

                        t - this.returnSince
                        < CONFIG.holdSeconds

                    ) {

                        return null;
                    }


                    // 至少兩張影格超過計數門檻

                    const result =

                        this.aboveCount >= 2

                            ? this.evaluate(
                                baseline,
                                range
                            )

                            : null;


                    this.phase = "ready";

                    this.lastLow = frame;

                    this.samples = [];

                    this.returnSince = null;

                    this.aboveCount = 0;

                    return result;

                }


                // 尚未完成下放，繼續收集資料

                this.returnSince = null;

                this.samples.push(frame);


                if (angle >= countAngle) {

                    this.aboveCount++;

                }


                // 超過30秒未完成，不計入動作

                if (

                    t - this.samples[0].timestamp > 30

                ) {

                    this.reset();

                }

            }

            return null;

        }


        // ==========================
        // 5. 判斷單次動作品質
        // ==========================

        evaluate(baseline, range) {

            const frames = this.samples;


            // 軀幹角度資料

            const torso = frames

                .map(f => f.torso_angle)

                .filter(Number.isFinite);


            // 手肘角度資料

            const elbow = frames

                .map(f => f.elbow_angle)

                .filter(Number.isFinite);


            // 完整動作時間

            const duration =

                frames.at(-1).timestamp

                - frames[0].timestamp;


            // 實際抬舉幅度

            const raiseRange =

                Math.max(
                    ...frames.map(f => f.arm_angle)
                )

                - baseline;


            // 確認有效資料比例

            const enough = values =>

                values.length >= 2

                && values.length / frames.length

                >= CONFIG.minFeatureRatio;


            // 軀幹角度變動幅度

            const torsoRange = enough(torso)

                ? Math.max(...torso)

                - Math.min(...torso)

                : null;


            const elbowReady = enough(elbow);

            const errors = [];


            // ======================
            // 錯誤一：抬舉幅度不足
            // ======================

            if (

                raiseRange

                < range * CONFIG.qualityRatio

            ) {

                errors.push("low_raise");

            }


            // ======================
            // 錯誤二：軀幹不穩定
            // ======================

            if (

                torsoRange !== null

                && torsoRange > CONFIG.torsoRange

            ) {

                errors.push("unstable_torso");

            }


            // ======================
            // 錯誤三：手肘角度不適當
            // ======================

            if (

                elbowReady

                && elbow.filter(

                    a => a < CONFIG.elbowMin

                        || a > CONFIG.elbowMax

                ).length >= 2

            ) {

                errors.push("elbow_angle");

            }


            // ======================
            // 錯誤四：動作速度過快
            // ======================

            if (duration < CONFIG.minDuration) {

                errors.push("too_fast");

            }


            // ======================
            // 6. 整理動作分析結果
            // ======================

            const readable =

                torsoRange !== null

                && elbowReady;


            return {

                status: errors.length

                    ? "incorrect"

                    : readable

                        ? "correct"

                        : "unreadable",

                errors,

                incomplete_analysis: !readable,

                duration_seconds: duration,

                raise_range: raiseRange,

                torso_range: torsoRange,

                elbow_min: elbow.length

                    ? Math.min(...elbow)

                    : null,

                elbow_max: elbow.length

                    ? Math.max(...elbow)

                    : null

            };

        }

    }


    // ==============================
    // 7. 提供給訓練模組使用
    // ==============================

    window.ReverseFlyMotion = {

        MotionAnalyzer,

        LABELS,

        CONFIG

    };

})();
