"""Bounded shutdown of one owned subprocess and its captured descendants."""

import asyncio

import psutil


async def stop_owned_process(process):
    # psutil identities protect against signalling a reused PID after parent exit.
    try:
        helpers = psutil.Process(process.pid).children(recursive=True)
    except psutil.NoSuchProcess:
        helpers = []
    try:
        process.terminate()
    except ProcessLookupError:
        pass
    for helper in helpers:
        try:
            helper.kill()
        except psutil.NoSuchProcess:
            pass
    try:
        await asyncio.wait_for(process.communicate(), 3)
    except TimeoutError:
        if process.returncode is None:
            try:
                process.kill()
            except ProcessLookupError:
                pass
        await asyncio.wait_for(process.communicate(), 3)
    if helpers:
        _, alive = await asyncio.to_thread(psutil.wait_procs, helpers, timeout=1)
        if alive:
            raise RuntimeError("An owned worker helper could not be stopped.")
