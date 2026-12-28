<img width="1280" height="720" alt="Gc1Pwh0ScyENABuHhg31mh_oXyE26BVEMJimGStwJ8FdAySi52WzAt4MXgA9kB2VOoThwLxuvKR5oEr5PcsRWo6d5KYAmuF8mpbLNFDHjI0ejezX4VuGynEiQqVZN7LxRyxwr_wdblamqGOtdrtPKW29mOLsjhw_FJWAQbbnxCqJjnjRJ5Gok4JWYe_91FEQ" src="https://github.com/user-attachments/assets/c8abe03c-ec65-47b5-a9d5-f4f31eefe587" />
# Facade Variations

Parametric facade studies for **Rhino 8** and **Grasshopper**, scripted in **Python 3**. Each folder is a separate step, with a Grasshopper definition (`.gh`) and the source of its script component (`.py`).

| Folder | What it does |
|---|---|
| [01_BasicFacade](01_BasicFacade/) | Rectangular facade split into equal panels. Inputs: width, height, panel width, panel height. |
| [02_VariableFacade](02_VariableFacade/) | Panel widths and row heights driven by math expressions, e.g. rows cycling 1.0 / 0.8 / 1.2. |
| [03_AttractorFacade](03_AttractorFacade/) | The variable facade with circular openings, sized by each panel's distance to an attractor point. |
| [04_GradientFacade](04_GradientFacade/) | A single perforated wall with a diagonal hole grid, solid frame and thickness, controlled by an attractor point placed in Rhino. |

## Requirements

- Rhino 8 with Grasshopper (built and tested on version 8.1)
- No extra plug-ins or Python packages

## How to use

1. For `04_GradientFacade`, open `gradient_facade.3dm` in Rhino first. It holds the attractor point.
2. Open the `.gh` file in Grasshopper.
3. Adjust the sliders and text panels.

To rebuild a definition by hand, add a **Script** component, paste in the `.py` file, and name the inputs and outputs as listed at the top of the file.

## Units

| Folder | Facade sizes | Opening radii |
|---|---|---|
| 01, 02 | Rhino model units | none |
| 03, 04 | metres (converted to model units) | millimetres |

In a millimetre document, the default sizes in 01 and 02 give a 12 x 9 **mm** facade. Use a metre document, or enter the sizes in millimetres and raise the slider limits.

## Notes

- **Moving the attractor (04):** if the pattern does not update, or lags one move behind, press **F5** in Grasshopper.
- **Panels not previewing:** in Rhino 8.1 the scripts need the component's `MarshalGuids` setting off. The included code and definitions handle this.

## Presentation

[05_Presentation/index.html](05_Presentation/index.html) is an animated, interactive explanation of the gradient wall for clients. Download it and open it in a web browser.
