// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {Ownable} from "@openzeppelin/contracts/access/Ownable.sol";

/// @title LoanAuditRegistry
/// @notice Append-only log of hashes for three kinds of Setora loan lifecycle events.
/// @dev    The contract stores no loan data, no amounts and no personal information.
///         It only remembers which event ids have been used and emits one event per
///         record. PostgreSQL remains the source of truth; this is a tamper-evidence
///         anchor, nothing more.
contract LoanAuditRegistry is Ownable {
    /// Accounts allowed to record events (the backend's writer account).
    mapping(address account => bool allowed) private _writers;

    /// Event ids already used, across ALL three event types.
    mapping(bytes32 eventId => bool used) private _recorded;

    event LoanCreated(
        bytes32 indexed eventId,
        bytes32 indexed loanRef,
        bytes32 recordHash,
        uint256 recordedAt
    );

    event FundingCompleted(
        bytes32 indexed eventId,
        bytes32 indexed loanRef,
        bytes32 recordHash,
        uint256 recordedAt
    );

    event RepaymentRecorded(
        bytes32 indexed eventId,
        bytes32 indexed loanRef,
        bytes32 recordHash,
        uint256 recordedAt
    );

    event WriterGranted(address indexed account);
    event WriterRevoked(address indexed account);

    error NotWriter(address account);
    error ZeroAddress();
    error ZeroValue();
    error DuplicateEvent(bytes32 eventId);

    modifier onlyWriter() {
        if (!_writers[msg.sender]) revert NotWriter(msg.sender);
        _;
    }

    constructor(address initialOwner) Ownable(initialOwner) {}

    // ------------------------------------------------------------------ writer management

    /// @notice Allow `account` to record events. Only the owner can call this.
    function grantWriter(address account) external onlyOwner {
        if (account == address(0)) revert ZeroAddress();
        _writers[account] = true;
        emit WriterGranted(account);
    }

    /// @notice Stop `account` from recording events. Only the owner can call this.
    function revokeWriter(address account) external onlyOwner {
        _writers[account] = false;
        emit WriterRevoked(account);
    }

    function isWriter(address account) external view returns (bool) {
        return _writers[account];
    }

    // ------------------------------------------------------------------ recording

    function recordLoanCreated(bytes32 eventId, bytes32 loanRef, bytes32 recordHash) external onlyWriter {
        _register(eventId, loanRef, recordHash);
        emit LoanCreated(eventId, loanRef, recordHash, block.timestamp);
    }

    function recordFundingCompleted(bytes32 eventId, bytes32 loanRef, bytes32 recordHash) external onlyWriter {
        _register(eventId, loanRef, recordHash);
        emit FundingCompleted(eventId, loanRef, recordHash, block.timestamp);
    }

    function recordRepaymentRecorded(bytes32 eventId, bytes32 loanRef, bytes32 recordHash) external onlyWriter {
        _register(eventId, loanRef, recordHash);
        emit RepaymentRecorded(eventId, loanRef, recordHash, block.timestamp);
    }

    /// @notice True if `eventId` has already been recorded under any event type.
    function isRecorded(bytes32 eventId) external view returns (bool) {
        return _recorded[eventId];
    }

    /// @dev Validation shared by the three record functions. The event is emitted by
    ///      the caller only after this has succeeded.
    function _register(bytes32 eventId, bytes32 loanRef, bytes32 recordHash) private {
        if (eventId == bytes32(0) || loanRef == bytes32(0) || recordHash == bytes32(0)) revert ZeroValue();
        if (_recorded[eventId]) revert DuplicateEvent(eventId);
        _recorded[eventId] = true;
    }
}
