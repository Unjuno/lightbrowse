# Packaging evidence data

This directory holds small, package-bound evidence tables needed for continued review. It does not hold application binaries, model weights, full audit artifacts, or source archives.

| File | Package identity | SHA-256 | Rows | Status |
| --- | --- | --- | ---: | --- |
| [`native-component-crosswalk-48156255430.csv`](native-component-crosswalk-48156255430.csv) | Windows review run `48156255430`; inventory SHA-256 `8e72cf0dc0f702de8a141e018fe4666df2c729ece93ca67ccd31dabad7597182` | `27935cf07241fd4e360257e7959e23da92d45e4b5e5a174567dfc70e557e6c48` | 115 | All candidate rows are **UNREVIEWED** |
| [`native-component-crosswalk-48184760753.csv`](native-component-crosswalk-48184760753.csv) | Windows review run `48184760753`; merge-source commit `9abe5813b99fc7225543c783720016ec4eec5075`; inventory SHA-256 `a33f28180bcc32ee0e0ab6c6a495bf12a4a909d893d8e2fe711900ce298a5ae9` | `ad13eae900af375bfc3756e52caeabe90da0add70bebf6fb5a4e73bc40a8b2e5` | 115 | All candidate rows are **UNREVIEWED** |
| [`native-component-crosswalk-48190516486.csv`](native-component-crosswalk-48190516486.csv) | Windows review run `48190516486`; merge-source commit `c069bca1e8d1e2c2d7352fb9ffa66e005f699e66`; inventory SHA-256 `08e7cc53c5e65b6bab22b11d7cdeb3cff2c84ff6c8c0b248e4fa97f84e7bb460` | `1b7a2a641eb7075824c56661e95d9a0a191d2a40e88b23b80b44533691e02d52` | 115 | All candidate rows are **UNREVIEWED** |
| [`native-component-crosswalk-48190570417.csv`](native-component-crosswalk-48190570417.csv) | Windows review run `48190570417`; source commit `00f0b6b610fe651c1c7c17696cd81fdd2af24338`; inventory SHA-256 `9cf66e915145910554610167ea7fd228165448222efa136209f2ba8a4f8a77c5` | `09b3992660fc3331ba4f949c2bbe98c5999e7d348cb73e0997129ffd9a202c29` | 115 | All candidate rows are **UNREVIEWED** |

The crosswalk is a technical candidate map from the exact package audit. Its component names, source references, license-expression candidates, and notice paths require per-file review against the shipped binary and applicable terms. Blank fields are unresolved. No row in this table establishes source correspondence, redistribution eligibility, legal clearance, or signing status.

When a new package is reviewed, preserve its crosswalk as a new file with a unique run ID and immutable package/inventory/hash binding. Do not overwrite prior snapshots or mark rows reviewed without recorded evidence and reviewer disposition. See the [native review queue](../native-review-queue.md) for the current gate and [license review](../license-review.md) for unresolved distribution questions.

The latest snapshot has 6 blank license-expression candidates and 6 blank notice paths. The paired manual run `48190570417` staged temporary Qt/PySide source candidates; that artifact has not been independently checked or made available to recipients. The PR run `48190516486` skipped source-candidate staging. GitHub artifact digests and package inventories are recorded in the [Windows review history](../windows-review-history.md); this verifies candidate-map identity only and does not clear licensing, source correspondence, relinking, privacy, or signing.
