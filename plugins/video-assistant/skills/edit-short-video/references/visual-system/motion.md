# Motion

The character and criteria of motion (including when to use physical effects such as drops, shake or dust) are in `brand-guide/motion.md`; this section sets the default numbers, which the brand's motion guide can override. Without that guide, physical effects go in one or two moments per piece.

- **Each thing enters as what it is:** a line is written, a page slides in, a stamp lands. The strongest entry of the screen goes to its protagonist, and the rest is plain or already set: when everything enters the same way, it reads as a template.
- Entries with emphasized deceleration, cubic-bezier(0.05, 0.7, 0.1, 1.0) or `power3.out`: text and labels 300 to 400 ms; cards and screenshots 400 to 500 ms; full screen up to 800 ms. Never more than 1000 ms.
- Exits with acceleration, cubic-bezier(0.3, 0.0, 0.8, 0.15) or `power2.in`: 150 to 250 ms, always shorter than their entry.
- Nothing linear except continuous drifts (texture drift, progress bars, parallax drift).
- Bounce or overshoot only on the main element of a scene, small, and never on subtitles.
- Elements of the same group enter with the same curve and a stagger of 40 to 80 ms.
- Between two main texts, the one leaving finishes before the next enters (maximum overlap 0.1 s). Never two main texts at once or two states of the same object visible at once.
- A key phrase can transform into something else (for example, into a header) instead of leaving: 450 to 600 ms, smooth curve at both ends (`power3.inOut`), in a single gesture. After scaling it stays at the least size of text or more ("Legibility and composition" in `references/visual-system/typography.md`).
- State changes (a check, a button that activates, a message that arrives): 150 to 350 ms, like a short pulse. The important change happens where it is best seen, not where it happened to end up.
- Shakes and camera hits: a few frames, and they return exactly to their position.
- **The background** changes with the content, never every so many seconds. It moves (the brand texture with a slow drift, or the place of the scene) to present the topic, to go from one idea to the next, in the key line and at the close; it is plain or still while there is something to read or look at, such as a form, a list or a screenshot. The brand texture, if the brand has one, is subtle and only goes on the background and behind cards.
- Icons, stickers and glyphs (arrows, focus brackets, illustrated stickers) only from `brand-guide/assets/icons/`, never hand-drawn. A one-ink glyph can be white or a palette color; illustrated stickers keep their colors. One or two per piece at most, following the icon rules of `visual-identity.md`. Use them only where the system already calls for a graphic (the arrow of a label, focus brackets over a screenshot); a new use is proposed to the user in the edit proposal.

## See also

- `references/visual-system/punch-ins-and-sounds.md`: camera changes and their sounds
- `references/visual-system/typography.md`: the least size of a text, after scaling
