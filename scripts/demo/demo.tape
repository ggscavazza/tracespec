# Records docs/assets/demo.gif from examples/shop with the real tool. From the root of the repository:
#
#   docker build -t tracespec-demo scripts/demo
#   docker run --rm -v "$PWD:/vhs" tracespec-demo scripts/demo/demo.tape
#
Output docs/assets/demo.gif

Set Shell bash
Set FontSize 17
Set Width 1180
Set Height 620
Set Padding 22
Set Framerate 12
Set TypingSpeed 28ms
Set Theme "Catppuccin Mocha"

Hide
Type "source scripts/demo/setup.sh"
Enter
Sleep 1s
Show

Type "# Every rule has a number. Where does FR-3 come from, and what proves it?"
Enter
Type "check.py . --trace FR-3"
Enter
Sleep 8s

Hide
Type "clear"
Enter
Sleep 300ms
Show

Type "# Somebody changes the discount from 10% to 20%, and tells nobody."
Enter
Type "sed -i 's/0.9/0.8/' shop/cart.py"
Enter
Sleep 1500ms
Type "check.py . --audit"
Enter
Sleep 7s
