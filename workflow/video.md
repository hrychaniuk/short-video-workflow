# STEP 5. VIDEO PROMPTS
When the images are approved, give one settings line, with «зрізати початок» where the storyboard has it, and one filled template in a code block for every shot. Describe what the images really show. For a shot that continues another one, first ask me for the last frame of the finished clip.

Template. Replace the angle brackets and drop a line that has nothing to say:

<video from the selected style snapshot>
CAMERA: <locked in place, or its move>.
MOTION: <group B: what moves, what drives it, which way, how far, in what order>.
CHANGING: <group C, each thing by name: how its surface or shape keeps changing, from the first second to the last>.
NEW: <group D, each thing by name: how it looks, where it starts, which way it goes, where it ends, and that new ones keep coming until the last frame. Then anything that appears later, and when>.
END: <the last moment>.
SOUND: <one or two quiet sounds that fit the scene>, ambient only.
Everything else keeps its place, shape and count.

- Every thing from groups B, C and D is named here. Compare the prompt with the motion map before you send it.
- Do not describe the look of what is already in the image, and do not list group A. Name a still thing only if a draft shows it moving by mistake.
- Say what happens, not what must not happen. Give seconds only when timing matters.
- Be as short as the shot allows, usually 50 to 140 words.

## Передача автору

Звір склад і напрям руху кожного плану з реально погодженим зображенням. Перевір, що файл відкривається, вертикальний, без титрів, відповідає паспорту і має потрібне кадрування. Використовуй build як заготовку, відредагуй результат. Збережи фінальний англійський текст для кожного плану окремо у prompts/s01-video-v01.txt тощо, без технічних заголовків, титрів або запиту на картинку. Запиши відносний шлях у shot["video_prompt"] всередині shots.json.

Запусти python3 short.py pack ID. Передай посилання на архів і короткий порядок завантаження. Вкажи, який кадр обрати стартовим, чи потрібен кінцевий, довжину, що обрізати. Титри додаються окремо в редакторі. Якщо архів не зібрався, назви відсутній матеріал і передай окремо вже готові плани. Не стверджуй, що комплект готовий, поки не відкрив і не перевірив файли.
