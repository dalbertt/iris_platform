# Sounds Directory

## Notification Sound

The notification system expects a file named `notification.mp3` in this directory.

### Recommended specifications:
- **Format**: MP3
- **Duration**: 0.5-1 second
- **Volume**: Moderate (not too loud)
- **Type**: Subtle notification chime or bell sound

### How to add the sound:
1. Find or create a short notification sound
2. Name it `notification.mp3`
3. Place it in this directory (`app/static/sounds/`)

### Fallback behavior:
If `notification.mp3` is not found, the notification system will still work but without sound. The JavaScript code gracefully handles the missing file and logs a warning to the console.

### Free sound resources:
- Freesound.org
- ZapSplat (free tier)
- Notification Sounds (iOS/Android stock sounds)
- Create your own using Audacity (open source)

### Example implementation:
```javascript
// In notifications.js
this.notificationSound = new Audio('/static/sounds/notification.mp3');

// Play with graceful fallback
this.notificationSound.play().catch(err => {
    console.warn('[Notifications] Could not play sound:', err);
});
```
