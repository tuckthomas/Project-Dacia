#[tokio::main]
async fn main() -> Result<(), Box<dyn std::error::Error>> {
    // Deliberately does not accept work. WP-08 will implement the durable queue.
    println!("Project Dacia worker scaffold: idle; no genetic processing enabled");
    tokio::signal::ctrl_c().await?;
    Ok(())
}
