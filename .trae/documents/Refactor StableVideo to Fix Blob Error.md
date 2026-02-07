# Fix Video Playback Error by Refactoring StableVideo

## Problem Analysis
The error `net::ERR_ABORTED blob:...` indicates that the browser failed to load a Blob URL. This is currently happening in the `StableVideo` component, which fetches the entire video file, converts it to a Blob, and creates a temporary URL.
- **Root Cause**: The Blob URL is likely being revoked (cleaned up) by React's lifecycle methods while the video player is still trying to buffer or load the content.
- **Performance Issue**: Fetching videos as Blobs forces the browser to download the entire file before playback can start, which disables streaming and consumes excessive memory.

## Proposed Solution
I will refactor `frontend/src/components/StableVideo.tsx` to use standard video loading instead of Blob URLs.

### Changes to `StableVideo.tsx`:
1.  **Remove Blob Logic**: Delete the `fetch`, `blob()`, and `URL.createObjectURL` code.
2.  **Direct URL Usage**: Set the `<video>` element's `src` attribute directly to the provided `url`. This allows the browser to handle streaming, buffering, and resource management natively.
3.  **Preserve Retry Logic**: Keep the existing `onError` handler that adds a timestamp query parameter to retry loading if the initial request fails (useful for cache busting or temporary network glitches).

This change will eliminate the `blob:` error, improve video loading performance, and fix the reported issue.
