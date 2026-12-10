import Link from "next/link";

export const metadata = { title: "Methods | ARCHOSAUR" };

// Plain-language summary of docs/ (SCIENTIFIC_SPEC.md, docs/validation.md, docs/research_report.md).
// Every number here is copied from those files; update both together.

export default function Methods() {
  return (
    <article className="page prose">
      <h1>Research methodology</h1>
      <p className="lede">
        ARCHOSAUR re-implements one published model and checks it numerically before using it. The model is a one-dimensional
        reaction–diffusion system in which GDF5, its inhibitor NOGGIN and the signalling readout pSMAD form a self-organising
        (Turing) pattern along a growing digit (Grall et al. 2024, <i>PNAS</i> 121(2):e2304470121).
      </p>

      <h2>The model</h2>
      <p>
        Four quantities change in space and time: free GDF5, free NOG, the GDF5–NOG complex (all three diffuse), and pSMAD (which does not).
        pSMAD represses transcription of both GDF5 and NOG; the GDF5 production term stands in for GDF5 mRNA, whose peaks mark
        candidate joint-associated regions. All quantities are non-dimensional; the paper gives no physical units. The equations,
        each term&apos;s biological assumption and the matching code are listed in <code>SCIENTIFIC_SPEC.md</code>; the{" "}
        <Link href="/network">gene network</Link> page shows the same mapping.
      </p>

      <h2>Sources and licences</h2>
      <ul>
        <li>Paper and supplement: CC BY 4.0. No figure from the paper is reproduced in this app.</li>
        <li>The authors&apos; MATLAB scripts have no licence. They were read for parameter values and algorithm structure only; no code was copied or translated.</li>
        <li>Single-cell data (GEO GSE130439) are documented but not used by the model.</li>
      </ul>

      <h2>Numerical methods</h2>
      <p>
        The main solver uses the paper&apos;s method class: a cosine (spectral) basis with backward-Euler diffusion and forward-Euler reaction.
        A second solver shares no code with it (finite differences with SciPy&apos;s adaptive BDF integrator). Agreement between the two is
        evidence of correctness rather than of a shared bug. The growing digit follows the supplement: tip and uniform growth, cells
        committing behind a patterning zone, and a reflective or PFR tip boundary.
      </p>

      <h2>Validation, pre-registered</h2>
      <p>Thresholds were written down before any comparison ran (<code>docs/validation_protocol.md</code>). Results, including failures:</p>
      <table>
        <thead><tr><th>Check</th><th>Result</th></tr></thead>
        <tbody>
          <tr><td>Periodic pattern with the published phase relations (Fig. 3B)</td><td><span className="pill pass">pass</span></td></tr>
          <tr><td>Simulated wavelength inside the band predicted by linear theory</td><td><span className="pill pass">pass</span> λ 9.0, band 6.41–10.12</td></tr>
          <tr><td>Independent solver agreement at dt ≤ 0.01</td><td><span className="pill pass">pass</span> NRMSE 0.0028 at dt 0.01, 0.0018 at dt 0.005</td></tr>
          <tr><td>Agreement at the published dt 0.02</td><td><span className="pill fail">fail</span> selects a neighbouring pattern; research runs use dt 0.01</td></tr>
          <tr><td>Peak count read from Fig. 3B</td><td><span className="pill fail">fail</span> 4 interior peaks vs about 6 in the figure (ambiguous)</td></tr>
          <tr><td>Doubling NOG removal from the Fig. 3B value shortens the wavelength</td><td><span className="pill fail">fail</span> the pattern disappears instead; at the lower values used in Fig. S7B and Fig. 5B, faster NOG removal does shorten it (checked afterwards)</td></tr>
          <tr><td>Equal-diffusivity parameter set (SI Fig. S2C)</td><td><span className="pill fail">fail</span> linearly stable, no pattern in either solver; unresolved</td></tr>
          <tr><td>Fig. 5B: faster growth, longer growth or faster NOG removal each add one band</td><td><span className="pill pass">pass</span> 10 of 10 seeds, dt 0.02 and 0.01</td></tr>
          <tr><td>Fig. 4E–F in-silico GDF5-signalling and NOG nulls</td><td><span className="pill pass">pass</span> (the GDF5 null is true by construction)</td></tr>
        </tbody>
      </table>
      <p>
        Reproduction status is therefore qualitative and partial. There is no comparison against the authors&apos; own numerical output,
        because MATLAB or Octave was not available.
      </p>

      <h2>What the studio does with this</h2>
      <p>
        Every plot in the <Link href="/studio">studio</Link> comes from a solver run on this machine, stored with its configuration, versions,
        checksum and warnings. Runs with modified coefficients are labelled as outside the validated presets. Identical settings reuse the stored
        run and say so. Exports contain everything needed to rerun the result with <code>archosaur run --request request.json</code>.
      </p>

      <h2>Limits</h2>
      <ul>
        <li>One spatial dimension and a growth formulation the authors call highly simplified.</li>
        <li>The model verifies mathematics and numerics; agreement with embryos is the authors&apos; result, not this project&apos;s.</li>
        <li>Birds are living dinosaurs, so the chicken digit is a real window on dinosaur-lineage limbs. This project does not reconstruct extinct genomes, predict extinct anatomy or design organisms.</li>
      </ul>
      <style>{`.prose{max-width:780px}.prose h1{font-size:28px;margin-bottom:12px}.prose h2{font-size:18px;margin:28px 0 8px}.prose p,.prose li{line-height:1.65}.prose ul{padding-left:20px}.prose td{font-size:14px}.lede{font-size:17px;color:var(--text)}`}</style>
    </article>
  );
}
