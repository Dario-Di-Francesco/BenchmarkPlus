# Attribution, licences and redistribution status

## Benchmark+

Original Benchmark+-specific code and documentation are licensed under the
European Union Public Licence version 1.2 (EUPL-1.2), to the extent that the
licensor has authority to license that material. The English licence text
is included in `LICENSE` at the distribution root. Author attribution is
limited to Benchmark+ as stated in the README.

## MARTe2 Core and MARTe2 Components

Original source notices identify Copyright 2015 Fusion for Energy (F4E),
European Joint Undertaking for ITER and the Development of Fusion Energy,
and EUPL version 1.1 or later. Preserve all original copyright, licence,
trademark, patent and warranty notices. The English EUPL 1.1 text is included
in `licenses/EUPL-1.1-EN.pdf`; the EUPL 1.2 text is in `LICENSE`.

Recovered build-source snapshots and documented binary transformations map
35 MARTe2 ELF files to seven base runtime artifacts. The compact runtime
source companion contains the retained source/build inputs and provenance
records; it has not been independently rebuilt. Its change inventory and
original notices must accompany source distribution. Exact historical
build-chain reproduction is not claimed.

## MARTe Debug

MARTe Debug is a separate component. Existing attribution and notices are
preserved; no new attribution or ownership statement is made. The recovered
base sources and I12.R1.3 patch map to the ten DebugService/TCPLogger
libraries. EUPL references in inherited makefiles alone do not establish
redistribution permission for the entire component. Applicable terms and
permission to distribute the binaries and corresponding sources remain to
be confirmed. This notice does not relicense MARTe Debug.

## External dependencies and other resources

NumPy and Matplotlib are system-installed dependencies, not redistributed
Python packages in this executable ZIP. The retained upstream resources in
the MARTe2 source companion include Plotly.js with its existing MIT notice.
Preserve and review the applicable third-party notices before release.

## Source availability and current status

Repository: https://git.ferrarinas.it/dario/BenchmarkPlus

The Benchmark+ source code is included in this package. The corresponding
MARTe2 and MARTe Debug source companions must be made accessible on this
repository's release page once the applicable redistribution requirements
are satisfied. The distribution remains a private candidate pending this
clearance and the final source/notice review. The functional freeze is
unchanged. No real-time qualification or public redistribution clearance
is asserted.

Official English licence sources:
- EUPL 1.2: https://interoperable-europe.ec.europa.eu/sites/default/files/custom-page/attachment/2020-03/EUPL-1.2%20EN.txt
- EUPL 1.1: https://interoperable-europe.ec.europa.eu/sites/default/files/custom-page/attachment/eupl1.1.-licence-en_0.pdf
