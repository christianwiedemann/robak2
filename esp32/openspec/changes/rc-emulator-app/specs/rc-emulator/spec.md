## rc-emulator

### Requirements

1. **Serial Connection**: Connect to CyberBrick TX via Web Serial API (115200 baud)
2. **Data Parsing**: Parse compact lines `>ESC_US,SRV_US\n` from serial stream
3. **Car Visualization**: Render top-down car on 2D canvas that moves/steers based on parsed values
4. **PWM Display**: Show current ESC µs and Servo µs as numeric overlay
5. **Connection UI**: "Connect" button triggers Web Serial pairing dialog
6. **Status Indicator**: Show connected/disconnected state
7. **Wrap-around**: Car wraps to opposite edge when leaving canvas bounds
8. **No dependencies**: Single HTML file with inline CSS and JS
