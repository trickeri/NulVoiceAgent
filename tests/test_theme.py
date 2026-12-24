"""Voice theme switching: "change theme red" -> nultheme. Never runs nultheme."""
import unittest

from nulvoiceagent import intents


class ThemeTest(unittest.TestCase):
    def test_switches(self):
        for text, scheme in {
            "Change theme red.": "red",
            "Change change theme red": "red",
            "Change theme read.": "red",
            "Change theme, blue.": "cyan",
            "Change the theme to purple.": "purple",
            "Hey Hermes, can you change the color scheme of the rice to green, please?": "green",
            "Switch to the orange theme.": "orange",
            "Set theme to black and white": "bw",
            "Change my rice to cyan": "cyan",
            "Go back to the cyan theme": "cyan",
            "Theme mono": "mono",
        }.items():
            got = intents.match(text)
            self.assertIsNotNone(got, text)
            self.assertEqual(got.argv, ["nultheme", scheme], text)

    def test_missing_color_changes_nothing(self):
        got = intents.match("Change theme yellow")
        self.assertEqual(got.argv, [])
        self.assertIn("no yellow theme", got.say)

    def test_chat_is_left_alone(self):
        for text in ("Tell Rice Claude our uh system theme is red.",
                     "I love the red theme", "Change the theme song",
                     "make the button red", "Change the theme of the video to red",
                     "what theme is this", "switch to the slyn voice"):
            self.assertIsNone(intents.try_theme(text), text)


if __name__ == "__main__":
    unittest.main()
