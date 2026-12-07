/**
 * Media slots for the public website.
 *
 * HERO_VIDEO: the project has no suitable footage yet, so the hero uses its original animated
 * scene. To add a background video, put optimised files in public/assets/video/ (a seamless
 * 8–15 s loop, 1920×1080 or smaller, WebM/VP9 about 2–4 MB plus an H.264 MP4 fallback, no audio)
 * and a poster frame, then set for example:
 *
 *   export const HERO_VIDEO = {
 *     webm: '/assets/video/hero.webm',
 *     mp4: '/assets/video/hero.mp4',
 *     poster: '/assets/video/hero-poster.webp',
 *   };
 *
 * The video plays muted, looped and inline, fades in only once it can play, pauses off-screen,
 * and is skipped with reduced motion or Data Saver.
 */
export const HERO_VIDEO = null;
