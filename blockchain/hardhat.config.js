require("@nomicfoundation/hardhat-ethers");
require("@nomicfoundation/hardhat-chai-matchers");

/**
 * Local development network only. Setora never deploys to a public chain.
 *
 * `npx hardhat node` starts a local EVM on http://127.0.0.1:8545 with
 * well-known test accounts. Those accounts hold no real value.
 */
module.exports = {
  solidity: {
    version: "0.8.28",
    settings: { optimizer: { enabled: true, runs: 200 } },
  },
  networks: {
    localhost: { url: "http://127.0.0.1:8545", chainId: 31337 },
  },
};
