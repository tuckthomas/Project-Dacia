use std::io::{self, Write};
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let family = std::env::args()
        .nth(1)
        .ok_or("expected a synthetic family ID")?;
    let result = dacia_reconstruction::reconstruct(&family)?;
    let mut stdout = io::stdout().lock();
    serde_json::to_writer(&mut stdout, &result)?;
    writeln!(stdout)?;
    Ok(())
}
