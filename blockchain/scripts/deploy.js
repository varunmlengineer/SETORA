/**
 * Deploy LoanAuditRegistry to the local Hardhat node and authorise the backend writer.
 *
 *   account #0  deploys the contract and becomes its owner
 *   account #1  is granted the writer role (the backend signs with this account)
 *
 * Writes deployments/localhost.json (address + ABI), which the backend reads.
 * Run with:  npm run deploy     (the node must already be running: npm run node)
 */
const fs = require("fs");
const path = require("path");
const hre = require("hardhat");

async function main() {
  const [owner, writer] = await hre.ethers.getSigners();
  const registry = await hre.ethers.deployContract("LoanAuditRegistry", [owner.address]);
  await registry.waitForDeployment();
  await (await registry.grantWriter(writer.address)).wait();

  const address = await registry.getAddress();
  const { chainId } = await hre.ethers.provider.getNetwork();
  const artifact = await hre.artifacts.readArtifact("LoanAuditRegistry");

  const out = path.join(__dirname, "..", "deployments", `${hre.network.name}.json`);
  fs.mkdirSync(path.dirname(out), { recursive: true });
  fs.writeFileSync(
    out,
    JSON.stringify(
      {
        contract: "LoanAuditRegistry",
        network: hre.network.name,
        chainId: Number(chainId),
        address,
        owner: owner.address,
        writer: writer.address,
        abi: artifact.abi,
      },
      null,
      2
    ) + "\n"
  );

  console.log(`LoanAuditRegistry deployed to ${address} (chain ${chainId})`);
  console.log(`  owner : ${owner.address}`);
  console.log(`  writer: ${writer.address}`);
  console.log(`  saved : ${path.relative(process.cwd(), out)}`);
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
