<p align="right"><b>English</b> | <a href="subject-models.zh-CN.md">简体中文</a></p>

# Optimized subject detection

**App → AF Models → Custom Optimized AF Models**. Choose models before building. **Recommended All 7** includes **E7.5-preview** for Bird. The camera uses the selected models automatically with Nikon’s subject-detection controls. There is no model selection row on the camera.

[Menu positions for v0.5.8-beta3 (Beta Prerelease)](../menu-positions.md)

[Home](../../README.md) &nbsp;·&nbsp; [Install](../install-and-flash.md) &nbsp;·&nbsp; [Recovery](../recovery.md) &nbsp;·&nbsp; [Features](../features-and-menus.md) &nbsp;·&nbsp; [Known limits](../known-limits.md) &nbsp;·&nbsp; [All guides](../README.md)

<p align="center"><img src="../images/disclaimer.svg" width="900" alt="High risk. Proceed at your own risk. This mod can potentially brick your camera. The author is not responsible for anything that happens. Support is not available for this repository. The code and the guides are 100% AI-generated and might contain errors. The author does not offer any support for a bricked or damaged camera, in any way, shape or form. Any issue about damage to your camera that is not proven to come from a concrete error will be removed. The author will not provide any decrypted Nikon code or any key. If you download, build, install or use it, you agree to this."></p>

> [!CAUTION]
> **Important: [Read before you start](../../README.md#read-before-you-start)**

> **Status** &nbsp;🟡 Built and checked in simulation. The same weights, except the default Bird model, ran on the owner's Zf as the [zf-afmodels](https://github.com/QHXWL/zf-afmodels) card module, and Auto detection stayed smooth there. Built into the firmware, they are not yet tested on a camera.

## What you get

The camera's own subject-detection models are replaced by the default optimized set combining [NNIIYYYX/e7.5-preview](https://github.com/NNIIYYYX/e7.5-preview) by **Hayes** (CC BY-NC-SA 4.0) for Bird and [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) by **YCX81** for the remaining 6 slots:

| Detector | Default model used | Source |
| --- | --- | --- |
| People | `PCNNP700` optimized | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |
| Animal | `PCNNP740` optimized | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |
| Bird | `PCNNP744_E75_PREVIEW` (`E7.5-preview`) | [NNIIYYYX/e7.5-preview](https://github.com/NNIIYYYX/e7.5-preview) |
| Vehicle | `PCNNP750` optimized | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |
| Airplane | `PCNNP754` optimized | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |
| Auto mode, animals | `QDATA_ANI` V2 | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |
| Auto mode, vehicles and airplanes | `QDATA_VEH` V2 | [YCX81/expeed7-models](https://github.com/YCX81/expeed7-models) |

In the app you can choose a model for each of the 7 detectors, or Nikon's own. There are 16 models in total, 5 of them for Bird (`E7.5-preview`, `V4`, `V3_CAL`, `V3` and `V2`).

The default Bird model (`E7.5-preview`) has its own licence: [NOTICE](../../NOTICE.md) says commercial use is not permitted. Another Bird model can be chosen in the app.

To use Nikon’s models in every slot, select **Stock Nikon AF (Unmodified)** on the **AF Models** tab before building.

## How it works

Nikon stores each model once in the main firmware, and the camera copies it into working memory at start-up without checking a checksum of the model bytes. The build writes each optimized model over Nikon's at the same place and the same size, the same way z8-modfusion does on the Z8. For the two Auto-mode detectors only the weight areas change. The parts the camera fills in at run time stay as Nikon shipped them.

## Notes

- There is no on/off switch in the camera. To get Nikon's models back, install an update built without this feature, or Nikon's own file.
- Remove `zf-afmodels.wlm` from the card when you use this firmware. The module would find the models already changed, and its Stock setting would not bring back Nikon's models.
- Credits: Bird `E7.5-preview` retrained bird-detection weights are by **Hayes** ([NNIIYYYX/e7.5-preview](https://github.com/NNIIYYYX/e7.5-preview), CC BY-NC-SA 4.0; repackaged into the Nikon Zf C 3.01 NOR container). The other 6 default slots and all 15 YCX81 variants & benchmarks are by **YCX81** ([YCX81/expeed7-models](https://github.com/YCX81/expeed7-models), CC BY-NC-SA 4.0 with a permission for commercial photography).

---

<p align="center"><a href="../features-and-menus.md">All features</a> &nbsp;·&nbsp; <a href="../known-limits.md">Known limits</a></p>
