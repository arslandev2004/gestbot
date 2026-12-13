# Concepts, explained with Gestro

**Information architecture** is deciding what screens exist, what each holds and how you move between them. In Gestro, "start the camera" lives in Live Studio, and "how do I make this sign" lives in the Gesture Guide.

**UI and UX.** The UI is what you see and press: the Stop button, its colour and size. The UX is the whole experience: whether you find it in a hurry and the robot really stops.

**Design system:** the shared rules and parts that screens are built from. Every Gestro screen uses the same buttons, spacing and status badges.

**Design tokens** are named values, such as `--color-danger-fill`. Components ask for the name, so dark mode changes the value in one place.

**Component-driven development:** build small parts, test each in all its states, then assemble screens. `PredictionReadout` is built once and used in Live Studio and the Testing Lab.

**Semantic HTML** means using the element that says what a thing is: `button` for Stop, `nav` for the sidebar, `table` for trial results. Keyboards and screen readers then work with little extra code.

**Responsive design:** the layout adapts to the space. Camera and robot sit side by side on a laptop and stack on a phone.

**Accessibility:** people can use it with a keyboard, a screen reader, zoom or reduced motion. Colour alone never says "stopped": there is also a word and a shape.

**Visual hierarchy:** size, position and contrast show what matters first. In Live Studio that is camera and robot, then the gesture name, then numbers.

**State management:** keeping track of what is true now (camera on, gesture, robot stopped) and updating only what depends on it.

**Separation of concerns:** each part has one job. The recogniser says "peace, 0.93"; it knows nothing about robots. The interpreter says "celebrate"; it knows nothing about cameras.

**Modular monolith:** one application to install and run, with clear modules inside. Gestro runs on one laptop, so separate network services would add work and no benefit.

**Why consistency matters:** once Stop is red and top right on one screen, you expect it there everywhere. Consistency means less to learn and fewer mistakes.

**Why real-time AI screens differ from dashboards.** A dashboard redraws when data arrives every few seconds. Gestro gets video and predictions many times a second on a laptop whose processor is also doing the recognition. So video bypasses React, each store updates only its own part, old frames are dropped instead of queued, readouts are throttled, and stop messages are never delayed. Predictions also flicker and can be wrong, so the interface waits for a stable one and says "Uncertain" when it should.
