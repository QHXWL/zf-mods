<p align="right"><b>English</b> | <a href="subject-models.zh-CN.md">简体中文</a></p>

# Optimized subject detection

Status: 🟡 Built and checked in simulation. The same weights ran on a camera as the [zf-afmodels](https://github.com/QHXWL/zf-afmodels) card module, and Auto detection stayed smooth there. Built into the firmware, they are not yet tested on a camera.

## What you get

The camera's own subject-detection models are replaced by the optimized versions from [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models):

| Detector | Model used |
| --- | --- |
| People | `PCNNP700` optimized |
| Animal | `PCNNP740` optimized |
| Bird | `PCNNP744` V4 |
| Vehicle (cars, motorcycles, bicycles, trains and buses) | `PCNNP750` optimized |
| Airplane | `PCNNP754` optimized |
| Auto mode, animals | `QDATA_ANI` V2 |
| Auto mode, vehicles and airplanes | `QDATA_VEH` V2 |

Trains are part of Nikon's Vehicle detection and of Auto. There is no separate train mode on the Zf or the Z8. The menus and detection modes stay Nikon's own.

## How it works

Nikon stores each model once in the main firmware, and the camera copies it into working memory at start-up without checking a checksum of the model bytes. The build writes each optimized model over Nikon's at the same place and the same size, the same way z8-modfusion does on the Z8. For the two Auto-mode detectors only the weight areas change. The parts the camera fills in at run time stay as Nikon shipped them.

## Notes

- There is no on/off switch in the camera. To get Nikon's models back, install an update built without this feature, or Nikon's own file.
- Remove `zf-afmodels.wlm` from the card when you use this firmware. The module would find the models already changed, and its Stock setting would not bring back Nikon's models.
- Credits: the weights and their benchmarks are by **YCX81**.
