const { expect } = require("chai");
const { ethers } = require("hardhat");
const { anyUint } = require("@nomicfoundation/hardhat-chai-matchers/withArgs");

const id = (text) => ethers.id(text); // keccak256 of a string -> a non-zero bytes32
const ZERO = ethers.ZeroHash;

const RECORDERS = [
  ["recordLoanCreated", "LoanCreated"],
  ["recordFundingCompleted", "FundingCompleted"],
  ["recordRepaymentRecorded", "RepaymentRecorded"],
];

describe("LoanAuditRegistry", function () {
  let registry, owner, writer, stranger;

  beforeEach(async function () {
    [owner, writer, stranger] = await ethers.getSigners();
    registry = await ethers.deployContract("LoanAuditRegistry", [owner.address]);
    await registry.grantWriter(writer.address);
  });

  describe("ownership and writer authorisation", function () {
    it("sets the deployer-supplied owner", async function () {
      expect(await registry.owner()).to.equal(owner.address);
    });

    it("lets the owner grant and revoke writers", async function () {
      await expect(registry.grantWriter(stranger.address))
        .to.emit(registry, "WriterGranted")
        .withArgs(stranger.address);
      expect(await registry.isWriter(stranger.address)).to.equal(true);

      await expect(registry.revokeWriter(stranger.address))
        .to.emit(registry, "WriterRevoked")
        .withArgs(stranger.address);
      expect(await registry.isWriter(stranger.address)).to.equal(false);
    });

    it("stops anyone else from granting or revoking writers", async function () {
      await expect(registry.connect(stranger).grantWriter(stranger.address))
        .to.be.revertedWithCustomError(registry, "OwnableUnauthorizedAccount")
        .withArgs(stranger.address);
      await expect(registry.connect(writer).revokeWriter(writer.address))
        .to.be.revertedWithCustomError(registry, "OwnableUnauthorizedAccount")
        .withArgs(writer.address);
    });

    it("refuses the zero address as a writer", async function () {
      await expect(registry.grantWriter(ethers.ZeroAddress)).to.be.revertedWithCustomError(
        registry,
        "ZeroAddress"
      );
    });

    it("does not make the owner a writer automatically", async function () {
      await expect(registry.recordLoanCreated(id("e"), id("loan"), id("hash")))
        .to.be.revertedWithCustomError(registry, "NotWriter")
        .withArgs(owner.address);
    });

    it("stops a revoked writer from recording", async function () {
      await registry.revokeWriter(writer.address);
      await expect(registry.connect(writer).recordLoanCreated(id("e"), id("loan"), id("hash")))
        .to.be.revertedWithCustomError(registry, "NotWriter")
        .withArgs(writer.address);
    });
  });

  for (const [fn, eventName] of RECORDERS) {
    describe(fn, function () {
      it(`emits ${eventName} with the given hashes and the block time`, async function () {
        const tx = await registry.connect(writer)[fn](id("event-1"), id("loan-1"), id("record-1"));
        const receipt = await tx.wait();
        const block = await ethers.provider.getBlock(receipt.blockNumber);
        await expect(tx)
          .to.emit(registry, eventName)
          .withArgs(id("event-1"), id("loan-1"), id("record-1"), block.timestamp);
        expect(await registry.isRecorded(id("event-1"))).to.equal(true);
      });

      it("can only be called by a writer", async function () {
        await expect(registry.connect(stranger)[fn](id("event-1"), id("loan-1"), id("record-1")))
          .to.be.revertedWithCustomError(registry, "NotWriter")
          .withArgs(stranger.address);
        expect(await registry.isRecorded(id("event-1"))).to.equal(false);
      });

      it("rejects zero values and emits nothing", async function () {
        const w = registry.connect(writer);
        for (const args of [
          [ZERO, id("loan-1"), id("record-1")],
          [id("event-1"), ZERO, id("record-1")],
          [id("event-1"), id("loan-1"), ZERO],
        ]) {
          await expect(w[fn](...args)).to.be.revertedWithCustomError(registry, "ZeroValue");
        }
        expect(await registry.isRecorded(id("event-1"))).to.equal(false);
      });

      it("rejects an event id that was already used", async function () {
        const w = registry.connect(writer);
        await w[fn](id("event-1"), id("loan-1"), id("record-1"));
        await expect(w[fn](id("event-1"), id("loan-1"), id("record-2")))
          .to.be.revertedWithCustomError(registry, "DuplicateEvent")
          .withArgs(id("event-1"));
      });
    });
  }

  describe("duplicate protection across event types", function () {
    it("an id used by one event type cannot be reused by any other", async function () {
      const w = registry.connect(writer);
      for (const [first] of RECORDERS) {
        const eventId = id(`shared-${first}`);
        await w[first](eventId, id("loan"), id("record"));
        for (const [other] of RECORDERS) {
          await expect(w[other](eventId, id("loan"), id("record")))
            .to.be.revertedWithCustomError(registry, "DuplicateEvent")
            .withArgs(eventId);
        }
      }
    });

    it("different ids for the same loan are all accepted", async function () {
      const w = registry.connect(writer);
      await expect(w.recordLoanCreated(id("a"), id("loan"), id("r1"))).to.emit(registry, "LoanCreated");
      await expect(w.recordFundingCompleted(id("b"), id("loan"), id("r2"))).to.emit(registry, "FundingCompleted");
      await expect(w.recordRepaymentRecorded(id("c"), id("loan"), id("r3")))
        .to.emit(registry, "RepaymentRecorded")
        .withArgs(id("c"), id("loan"), id("r3"), anyUint);
      await expect(w.recordRepaymentRecorded(id("d"), id("loan"), id("r4"))).to.emit(registry, "RepaymentRecorded");
    });
  });

  describe("isRecorded", function () {
    it("is false for unknown ids and true once recorded", async function () {
      expect(await registry.isRecorded(id("nothing"))).to.equal(false);
      await registry.connect(writer).recordFundingCompleted(id("something"), id("loan"), id("record"));
      expect(await registry.isRecorded(id("something"))).to.equal(true);
      expect(await registry.isRecorded(id("nothing"))).to.equal(false);
    });
  });

  it("stores no loan data: the only state is writers and used event ids", async function () {
    const artifact = await hre.artifacts.readArtifact("LoanAuditRegistry");
    const views = artifact.abi.filter((f) => f.type === "function" && f.stateMutability === "view").map((f) => f.name);
    expect(views.sort()).to.deep.equal(["isRecorded", "isWriter", "owner"]);
  });
});
