import tkinter as tk
import random
import time

class VoiceUI:
    def __init__(self):
        self.energy = 0.0
        self.last_active = time.time()

        # ---------- Window ----------
        self.root = tk.Tk()
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.attributes("-transparentcolor", "black")
        self.root.configure(bg="black")

        # 🔹 SMALL SIZE
        self.width = 260
        self.height = 70
        self.center_y = self.height // 2

        # ---- TOP CENTER ----
        screen_width = self.root.winfo_screenwidth()
        x = (screen_width - self.width) // 2
        y = 15
        self.root.geometry(f"{self.width}x{self.height}+{x}+{y}")

        self.canvas = tk.Canvas(
            self.root,
            width=self.width,
            height=self.height,
            bg="black",
            highlightthickness=0
        )
        self.canvas.pack()

        # ---------- Wave bars ----------
        self.bar_count = 22          # fewer bars
        self.bar_width = 4           # thinner bars
        self.spacing = 4
        self.max_height = 28         # smaller movement

        self.bars = []
        start_x = (self.width - (self.bar_count * (self.bar_width + self.spacing))) // 2

        for i in range(self.bar_count):
            x = start_x + i * (self.bar_width + self.spacing)
            bar = self.canvas.create_rectangle(
                x,
                self.center_y,
                x + self.bar_width,
                self.center_y,
                fill="#ffffff",
                outline=""
            )
            self.bars.append(bar)

        self.animate()

    # Called from other threads
    def set_status(self, status):
        self.last_active = time.time()

    def set_energy(self, value):
        self.energy = max(0.0, min(1.0, value))
        self.last_active = time.time()

    def animate(self):
        VOICE_THRESHOLD = 0.04

        # ---- No voice → hide ----
        if self.energy < VOICE_THRESHOLD:
            for bar in self.bars:
                x1, _, x2, _ = self.canvas.coords(bar)
                self.canvas.coords(bar, x1, self.center_y, x2, self.center_y)
            self.root.after(40, self.animate)
            return

        # ---- Voice detected → proportional movement ----
        for i, bar in enumerate(self.bars):
            distance = abs(i - self.bar_count / 2)
            center_weight = max(0.35, 1 - distance / (self.bar_count / 2))

            base_height = self.energy * self.max_height * center_weight
            variation = random.uniform(0.9, 1.1)

            height = base_height * variation

            x1, _, x2, _ = self.canvas.coords(bar)
            self.canvas.coords(
                bar,
                x1,
                self.center_y - height,
                x2,
                self.center_y + height
            )

        # Smooth decay
        self.energy *= 0.90
        self.root.after(30, self.animate)

    def start(self):
        self.root.mainloop()
