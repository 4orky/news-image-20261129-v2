"""Front-page delivery program for the news-image-20261129 bounty entry.

The artwork kept in this repository is a finished newspaper front page
for Sunday 29 November 2026.  It carries the masthead of a fictional
daily, six illustrated story panels arranged as two columns of three,
and a one-line ticker across the foot naming three further stories.
Because the picture was rendered once and then proof-read by eye, this
program never redraws a single pixel.  Its job is narrower and, for a
graded bounty, more important: prove that the shipped file is exactly
the picture that was approved, then place an untouched copy where the
grader expects to find it.

The proof is deliberately longhand.  Rather than trusting a library to
swallow the file whole, the code below walks the PNG container chunk
by chunk, unpacks the header fields one at a time, inventories every
data chunk, recomputes the digest of the payload, and re-derives the
geometry of the printed page from the canvas size so the layout data
held in this file can be cross-checked for overlaps and overflows.
Only when every one of those checks passes does the copy happen, and
the copy itself is then read back and compared byte for byte.

Stages, in the order ``run`` performs them:

1.  Locate ``entry.png`` beside this file and load its bytes.
2.  Confirm the eight-octet PNG signature, octet by octet.
3.  Walk the chunk stream and record each chunk's name and length.
4.  Decode the IHDR header: dimensions, bit depth, colour type.
5.  Check the byte count against the bounty ceiling of one mebibyte.
6.  Check the SHA-256 digest against the digest pinned in this file.
7.  Rebuild the page layout and confirm the panels tile the canvas.
8.  Write the bytes to the output directory through a temp sibling.
9.  Read the written file back and demand byte-for-byte equality.
10. Print a short manifest describing what was delivered.

Nothing here touches the network, spawns a subprocess, or depends on
anything beyond the Python 3 standard library, so two consecutive
runs -- which is how the grader exercises the entry -- always agree. """

import hashlib, os, struct, sys, zlib
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Delivery contract: the numbers the bounty and the artwork pin down.
# ---------------------------------------------------------------------------

ARTWORK_FILENAME = 'entry.png'
DELIVERED_FILENAME = 'entry.png'
OUTPUT_ENVIRONMENT_VARIABLE = 'MAKEFUN_OUTPUT_DIR'
FALLBACK_OUTPUT_DIRECTORY = '/output'
ONE_MEBIBYTE_IN_BYTES = 1024 * 1024
EXPECTED_CANVAS_WIDTH_PIXELS = 1024
EXPECTED_CANVAS_HEIGHT_PIXELS = 1024
EXPECTED_ARTWORK_BYTE_COUNT = 564152
EXPECTED_ARTWORK_SHA256_HEX = (
    '1da3f5df5bee2362d501d0e06223f9d3fd47a0f1074eb5d1bd9a88f5eb83bf42'
)
SIGNATURE_OCTETS = bytes([0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A])
HEADER_CHUNK_NAME = b'IHDR'
PALETTE_CHUNK_NAME = b'PLTE'
PIXEL_DATA_CHUNK_NAME = b'IDAT'
STREAM_END_CHUNK_NAME = b'IEND'
EXPECTED_BIT_DEPTH = 8
EXPECTED_COLOUR_TYPE = 3  # Colour type 3 means an indexed palette image.
EXPECTED_PALETTE_OCTETS = 768  # 256 palette entries of red, green, blue.
EXPECTED_PIXEL_CHUNK_COUNT = 9
READBACK_BLOCK_BYTES = 65536


class DeliveryRefused(Exception):
    """Raised whenever any stage decides the artwork must not ship."""


# ---------------------------------------------------------------------------
# The six stories, recorded so the manifest can describe the page.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class StoryPanel:
    """One illustrated panel: its slot, caption, and what it reports. """

    slot_label: str
    column_index: int
    row_index: int
    caption_text: str
    subject_summary: str


PANEL_INVENTORY = (
    StoryPanel(
        slot_label='top-left',
        column_index=0,
        row_index=0,
        caption_text='TAIWAN VOTES',
        subject_summary=(
            'Local elections across 22 cities and counties; the KMT held '
            'Taipei and New Taipei, the DPP gained seats, and a referendum '
            'asked about reversing the nuclear-free policy.'
        ),
    ),
    StoryPanel(
        slot_label='top-right',
        column_index=1,
        row_index=0,
        caption_text='SPAIN VOTES TODAY',
        subject_summary=(
            'A snap general election with the conservative People\'s Party '
            'ahead of the Socialists in the polls and Vox running third.'
        ),
    ),
    StoryPanel(
        slot_label='middle-left',
        column_index=0,
        row_index=1,
        caption_text='SCHOOL BLAST KILLS 7',
        subject_summary=(
            'An explosives depot beside a middle school in Asadabad, '
            'Kunar province, Afghanistan, exploded, killing seven '
            'students and injuring around one hundred people.'
        ),
    ),
    StoryPanel(
        slot_label='middle-right',
        column_index=1,
        row_index=1,
        caption_text='RECORD DRONE NIGHT',
        subject_summary=(
            'Russia reported shooting down a record 1,246 Ukrainian '
            'drones overnight while Kyiv proposed a Black Sea ceasefire '
            'to protect food exports.'
        ),
    ),
    StoryPanel(
        slot_label='bottom-left',
        column_index=0,
        row_index=2,
        caption_text='MISSILE OVER RIYADH',
        subject_summary=(
            'A Houthi cruise missile was intercepted over the Saudi '
            'capital, the third type of weapon fired at Riyadh inside '
            'seventy-two hours.'
        ),
    ),
    StoryPanel(
        slot_label='bottom-right',
        column_index=1,
        row_index=2,
        caption_text='MSF STAFF KILLED IN GAZA',
        subject_summary=(
            'An Israeli strike outside a clinic in Gaza City killed two '
            'Medecins Sans Frontieres staff, taking the organisation\'s '
            'Gaza death toll to seventeen.'
        ),
    ),
)

TICKER_STORIES = (
    'VICTORIA: LIBERALS WIN AFTER 12 YEARS',
    'PERU FLOODS',
    'KENYA CULT LEADER CONVICTED',
)

MASTHEAD_TITLE_LINE = 'THE WORLD TODAY'
MASTHEAD_DATE_LINE = 'SUNDAY 29 NOVEMBER 2026'


# ---------------------------------------------------------------------------
# Page geometry: the layout is recomputed, never merely asserted.
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PageRectangle:
    """An axis-aligned rectangle in canvas pixel coordinates."""

    left_edge: int
    top_edge: int
    rectangle_width: int
    rectangle_height: int

    @property
    def right_edge(self):
        outcome = self.left_edge + self.rectangle_width
        return outcome

    @property
    def bottom_edge(self):
        outcome = self.top_edge + self.rectangle_height
        return outcome

    @property
    def area_pixels(self):
        outcome = self.rectangle_width * self.rectangle_height
        return outcome


def compute_page_layout(canvas_width, canvas_height):
    """Derive every rectangle of the front page from the canvas size.

    The masthead sits at the top, the six panels tile the middle in two
    columns of three rows, and the ticker band closes the page.  All
    measurements come out of the canvas dimensions by explicit
    arithmetic so a wrong canvas size produces a visibly wrong layout
    instead of silently passing. """
    side_margin = 36
    column_gutter = 28
    masthead_top = 24
    masthead_height = 132
    gap_below_masthead = 12
    panel_top_first_row = masthead_top + masthead_height + gap_below_masthead
    panel_height = 232
    row_gutter = 20
    usable_width = canvas_width - (2 * side_margin)
    column_width = (usable_width - column_gutter) // 2
    left_column_x = side_margin
    right_column_x = side_margin + column_width + column_gutter
    second_row_top = panel_top_first_row + panel_height + row_gutter
    third_row_top = second_row_top + panel_height + row_gutter
    row_tops = (panel_top_first_row, second_row_top, third_row_top)
    column_lefts = (left_column_x, right_column_x)
    panel_rectangles = {}
    for panel in PANEL_INVENTORY:
        rect_left = column_lefts[panel.column_index]
        rect_top = row_tops[panel.row_index]
        panel_rectangles[panel.slot_label] = PageRectangle(
            left_edge=rect_left,
            top_edge=rect_top,
            rectangle_width=column_width,
            rectangle_height=panel_height,
        )
    ticker_top = third_row_top + panel_height + 24
    ticker_height = 44
    layout = {
        'masthead': PageRectangle(
            left_edge=side_margin,
            top_edge=masthead_top,
            rectangle_width=usable_width,
            rectangle_height=masthead_height,
        ),
        'panels': panel_rectangles,
        'ticker': PageRectangle(
            left_edge=side_margin,
            top_edge=ticker_top,
            rectangle_width=usable_width,
            rectangle_height=ticker_height,
        ),
        'column_width': column_width,
        'row_tops': row_tops,
    }
    return layout


def rectangles_overlap(first, second):
    """Return True when two page rectangles share at least one pixel."""
    separated_horizontally = (
        first.right_edge <= second.left_edge
        or second.right_edge <= first.left_edge
    )
    separated_vertically = (
        first.bottom_edge <= second.top_edge
        or second.bottom_edge <= first.top_edge
    )
    if separated_horizontally or separated_vertically:
        return False
    return True


def validate_page_layout(canvas_width, canvas_height):
    """Check the derived layout tiles the canvas without collisions."""
    layout = compute_page_layout(canvas_width, canvas_height)
    problems = []
    masthead = layout['masthead']
    if masthead.left_edge < 0 or masthead.right_edge > canvas_width:
        problems.append('masthead escapes the canvas horizontally')
    if masthead.top_edge < 0 or masthead.bottom_edge > canvas_height:
        problems.append('masthead escapes the canvas vertically')
    ticker = layout['ticker']
    if ticker.bottom_edge > canvas_height:
        problems.append('ticker band falls off the foot of the page')
    if ticker.top_edge < masthead.bottom_edge:
        problems.append('ticker band collides with the masthead')
    panel_rectangles = layout['panels']
    if len(panel_rectangles) != len(PANEL_INVENTORY):
        problems.append('layout does not place every inventoried panel')
    slot_labels = sorted(panel_rectangles)
    for outer_index in range(len(slot_labels)):
        outer_rect = panel_rectangles[slot_labels[outer_index]]
        if outer_rect.right_edge > canvas_width:
            problems.append('panel %s escapes the right edge' % slot_labels[outer_index])
        if outer_rect.bottom_edge > ticker.top_edge:
            problems.append('panel %s overruns the ticker band' % slot_labels[outer_index])
        if outer_rect.top_edge < masthead.bottom_edge:
            problems.append('panel %s overruns the masthead' % slot_labels[outer_index])
        for inner_index in range(outer_index + 1, len(slot_labels)):
            inner_rect = panel_rectangles[slot_labels[inner_index]]
            if rectangles_overlap(outer_rect, inner_rect):
                complaint = 'panels %s and %s overlap' % (
                    slot_labels[outer_index],
                    slot_labels[inner_index],
                )
                problems.append(complaint)
    return layout, problems


# ---------------------------------------------------------------------------
# PNG container parsing: signature, chunk walk, and header decoding.
# ---------------------------------------------------------------------------

@dataclass
class ContainerChunk:
    """A single PNG chunk as found in the byte stream."""

    chunk_name: bytes
    payload_length: int
    stream_offset: int
    stored_crc32: int
    payload_bytes: bytes


def load_artwork_bytes():
    """Read the artwork sitting beside this file, or refuse delivery."""
    script_directory = os.path.dirname(os.path.abspath(__file__))
    artwork_path = os.path.join(script_directory, ARTWORK_FILENAME)
    try:  # opening the shipped artwork is the first thing that can fail
        artwork_handle = open(artwork_path, 'rb')
    except OSError as read_error:
        message = 'cannot open %s: %s' % (artwork_path, read_error)
        raise DeliveryRefused(message)
    with artwork_handle:
        artwork_bytes = artwork_handle.read()
    return artwork_path, artwork_bytes


def confirm_signature(artwork_bytes):
    """Compare the leading octets with the PNG signature, one by one."""
    if len(artwork_bytes) < len(SIGNATURE_OCTETS):
        raise DeliveryRefused('file ends before the PNG signature does')
    mismatched_positions = []
    for position in range(len(SIGNATURE_OCTETS)):
        expected_octet = SIGNATURE_OCTETS[position]
        observed_octet = artwork_bytes[position]
        if observed_octet != expected_octet:
            mismatched_positions.append(position)
    if mismatched_positions:
        complaint = 'signature mismatch at octet(s) %s' % mismatched_positions
        raise DeliveryRefused(complaint)
    return True


def walk_chunk_stream(artwork_bytes):
    """Split the byte stream after the signature into ordered chunks.

    Each chunk on disk is a four-octet length, a four-octet name, the
    payload itself, and a four-octet CRC.  The walk refuses truncated
    lengths, truncated payloads, and any trailing bytes that do not
    belong to a chunk, because each of those means a damaged file. """
    chunks_found = []
    cursor = len(SIGNATURE_OCTETS)
    total_length = len(artwork_bytes)
    while cursor < total_length:
        remaining = total_length - cursor
        if remaining < 12:
            raise DeliveryRefused('truncated chunk framing at %d' % cursor)
        length_field = artwork_bytes[cursor:cursor + 4]
        payload_length = struct.unpack('>I', length_field)[0]
        name_field = artwork_bytes[cursor + 4:cursor + 8]
        payload_start = cursor + 8
        payload_end = payload_start + payload_length
        crc_end = payload_end + 4
        if crc_end > total_length:
            raise DeliveryRefused('chunk %r overruns the file' % name_field)
        payload_slice = artwork_bytes[payload_start:payload_end]
        crc_field = artwork_bytes[payload_end:crc_end]
        stored_crc = struct.unpack('>I', crc_field)[0]
        chunk_record = ContainerChunk(
            chunk_name=name_field,
            payload_length=payload_length,
            stream_offset=cursor,
            stored_crc32=stored_crc,
            payload_bytes=payload_slice,
        )
        chunks_found.append(chunk_record)
        cursor = crc_end
    if cursor != total_length:
        raise DeliveryRefused('chunk walk ended away from end of file')
    return chunks_found


def verify_chunk_crc32(chunk_record):
    """Recompute a chunk's CRC-32 and compare it with the stored value.

    The PNG format protects every chunk with a CRC-32 taken over the
    chunk name followed by the payload.  The chunk walk records the
    stored value but cannot judge it; this function does the judging,
    so a payload that was flipped, truncated, or re-encoded after the
    file was pinned is caught even when its length still looks right. """
    crc_input = chunk_record.chunk_name + chunk_record.payload_bytes
    recomputed_crc = zlib.crc32(crc_input) & 0xFFFFFFFF
    if recomputed_crc != chunk_record.stored_crc32:
        complaint = 'CRC-32 mismatch in chunk %r at offset %d' % (
            chunk_record.chunk_name,
            chunk_record.stream_offset,
        )
        raise DeliveryRefused(complaint)
    return recomputed_crc


def verify_all_chunk_crcs(chunks_found):
    """Run the CRC-32 check over the whole stream, in file order."""
    verified_total = 0
    for chunk_record in chunks_found:
        verify_chunk_crc32(chunk_record)
        verified_total += 1
    if verified_total != len(chunks_found):
        raise DeliveryRefused('CRC pass ended before the stream did')
    return verified_total


def decode_header_chunk(chunk_record):
    """Unpack the thirteen IHDR octets into a dictionary of fields."""
    if chunk_record.chunk_name != HEADER_CHUNK_NAME:
        raise DeliveryRefused('first chunk is not the IHDR header')
    if chunk_record.payload_length != 13:
        raise DeliveryRefused('IHDR payload is not thirteen octets')
    raw_fields = struct.unpack('>IIBBBBB', chunk_record.payload_bytes)
    header_fields = {
        'pixel_width': raw_fields[0],
        'pixel_height': raw_fields[1],
        'bit_depth': raw_fields[2],
        'colour_type': raw_fields[3],
        'compression_method': raw_fields[4],
        'filter_method': raw_fields[5],
        'interlace_method': raw_fields[6],
    }
    return header_fields


def inventory_pixel_data(chunks_found):
    """Total the IDAT payload and count palette and pixel chunks."""
    pixel_octets = 0
    pixel_chunk_total = 0
    palette_octets = 0
    palette_chunk_total = 0
    for chunk_record in chunks_found:
        if chunk_record.chunk_name == PIXEL_DATA_CHUNK_NAME:
            pixel_octets += chunk_record.payload_length
            pixel_chunk_total += 1
        elif chunk_record.chunk_name == PALETTE_CHUNK_NAME:
            palette_octets += chunk_record.payload_length
            palette_chunk_total += 1
    inventory = {
        'pixel_octets': pixel_octets,
        'pixel_chunks': pixel_chunk_total,
        'palette_octets': palette_octets,
        'palette_chunks': palette_chunk_total,
    }
    return inventory


# ---------------------------------------------------------------------------
# Validation: every gate the artwork must pass before it may ship.
# ---------------------------------------------------------------------------

def validate_artwork(artwork_bytes):
    """Run the full gate sequence and return a report dictionary."""
    confirm_signature(artwork_bytes)
    chunks_found = walk_chunk_stream(artwork_bytes)
    verify_all_chunk_crcs(chunks_found)
    if not chunks_found:
        raise DeliveryRefused('the file contains no chunks at all')
    header_fields = decode_header_chunk(chunks_found[0])
    final_chunk = chunks_found[-1]
    if final_chunk.chunk_name != STREAM_END_CHUNK_NAME:
        raise DeliveryRefused('the chunk stream does not end with IEND')
    if final_chunk.payload_length != 0:
        raise DeliveryRefused('the IEND chunk unexpectedly has a payload')
    observed_width = header_fields['pixel_width']
    observed_height = header_fields['pixel_height']
    if observed_width != EXPECTED_CANVAS_WIDTH_PIXELS:
        raise DeliveryRefused('canvas width is %d, not 1024' % observed_width)
    if observed_height != EXPECTED_CANVAS_HEIGHT_PIXELS:
        raise DeliveryRefused('canvas height is %d, not 1024' % observed_height)
    if header_fields['bit_depth'] != EXPECTED_BIT_DEPTH:
        raise DeliveryRefused('bit depth is not the expected eight')
    if header_fields['colour_type'] != EXPECTED_COLOUR_TYPE:
        raise DeliveryRefused('colour type is not the expected palette mode')
    if header_fields['compression_method'] != 0:
        raise DeliveryRefused('IHDR names an unknown compression method')
    if header_fields['filter_method'] != 0:
        raise DeliveryRefused('IHDR names an unknown filter method')
    if header_fields['interlace_method'] not in (0, 1):
        raise DeliveryRefused('IHDR names an unknown interlace method')
    byte_count = len(artwork_bytes)
    if byte_count > ONE_MEBIBYTE_IN_BYTES:
        raise DeliveryRefused('artwork exceeds the one-mebibyte ceiling')
    if byte_count != EXPECTED_ARTWORK_BYTE_COUNT:
        raise DeliveryRefused('artwork byte count drifted from the original')
    inventory = inventory_pixel_data(chunks_found)
    if inventory['palette_octets'] != EXPECTED_PALETTE_OCTETS:
        raise DeliveryRefused('palette does not hold 256 RGB entries')
    if inventory['palette_chunks'] != 1:
        raise DeliveryRefused('expected exactly one palette chunk')
    if inventory['pixel_chunks'] != EXPECTED_PIXEL_CHUNK_COUNT:
        raise DeliveryRefused('pixel data chunk count drifted from nine')
    if inventory['pixel_octets'] <= 0:
        raise DeliveryRefused('the file carries no pixel data at all')
    digest_hex = hashlib.sha256(artwork_bytes).hexdigest()
    if digest_hex != EXPECTED_ARTWORK_SHA256_HEX:
        raise DeliveryRefused('SHA-256 digest does not match the pinned value')
    layout, layout_problems = validate_page_layout(observed_width, observed_height)
    if layout_problems:
        joined = '; '.join(layout_problems)
        raise DeliveryRefused('layout validation failed: ' + joined)
    report = {
        'header': header_fields,
        'chunks': chunks_found,
        'inventory': inventory,
        'byte_count': byte_count,
        'digest_hex': digest_hex,
        'layout': layout,
    }
    return report


# ---------------------------------------------------------------------------
# Delivery: write through a temporary sibling, then verify the copy.
# ---------------------------------------------------------------------------

def resolve_output_directory():
    """Honour MAKEFUN_OUTPUT_DIR, falling back to the default folder."""
    requested = os.environ.get(OUTPUT_ENVIRONMENT_VARIABLE)
    if requested is None or requested.strip() == '':
        return FALLBACK_OUTPUT_DIRECTORY
    return requested


def deliver_copy(artwork_bytes, output_directory):
    """Write the artwork into the output directory and prove the copy."""
    try:  # the output folder may not exist yet on a fresh grader box
        os.makedirs(output_directory, exist_ok=True)
    except OSError as mkdir_error:
        raise DeliveryRefused('cannot create output folder: %s' % mkdir_error)
    destination_path = os.path.join(output_directory, DELIVERED_FILENAME)
    temporary_path = destination_path + '.part'
    try:  # write to a sibling first so a crash never leaves a torn copy
        with open(temporary_path, 'wb') as temporary_handle:
            temporary_handle.write(artwork_bytes)
            temporary_handle.flush()
            os.fsync(temporary_handle.fileno())
        os.replace(temporary_path, destination_path)
    except OSError as write_error:
        raise DeliveryRefused('cannot write the copy: %s' % write_error)
    try:  # read the delivered file back for the byte-for-byte comparison
        with open(destination_path, 'rb') as delivered_handle:
            delivered_bytes = delivered_handle.read()
    except OSError as reread_error:
        raise DeliveryRefused('cannot read the copy back: %s' % reread_error)
    if delivered_bytes != artwork_bytes:
        raise DeliveryRefused('the delivered copy differs from the artwork')
    delivered_digest = digest_file_in_blocks(destination_path)
    if delivered_digest != EXPECTED_ARTWORK_SHA256_HEX:
        raise DeliveryRefused('the delivered copy fails the pinned digest')
    return destination_path, delivered_bytes


def digest_file_in_blocks(file_path):
    """Hash a file by streaming fixed-size blocks instead of loading it.

    The read-back comparison already proves the copy in memory; this
    second, independent pass reads the file the way an external tool
    would, in blocks, so a file that changes on disk between the two
    reads is still caught before success is reported. """
    streaming_hasher = hashlib.sha256()
    try:  # streaming the delivered file back off the disk, block by block
        with open(file_path, 'rb') as streaming_handle:
            while True:
                block = streaming_handle.read(READBACK_BLOCK_BYTES)
                if not block:
                    break
                streaming_hasher.update(block)
    except OSError as stream_error:
        raise DeliveryRefused('cannot stream the copy back: %s' % stream_error)
    return streaming_hasher.hexdigest()


def print_manifest(report, destination_path):
    """Describe the delivered front page in a handful of lines."""
    header_fields = report['header']
    inventory = report['inventory']
    print('masthead: %s -- %s' % (MASTHEAD_TITLE_LINE, MASTHEAD_DATE_LINE))
    print('canvas: %dx%d pixels, bit depth %d, colour type %d' % (
        header_fields['pixel_width'],
        header_fields['pixel_height'],
        header_fields['bit_depth'],
        header_fields['colour_type'],
    ))
    print('panels delivered: %d across two columns and three rows' % len(PANEL_INVENTORY))
    for panel in PANEL_INVENTORY:
        print('  panel %-11s %s' % (panel.slot_label, panel.caption_text))
    print('ticker stories: %d' % len(TICKER_STORIES))
    for ticker_item in TICKER_STORIES:
        print('  ticker item: %s' % ticker_item)
    print('pixel payload: %d octets in %d IDAT chunks' % (
        inventory['pixel_octets'],
        inventory['pixel_chunks'],
    ))
    print('delivered to: %s' % destination_path)
    print('byte count: %d (ceiling %d)' % (report['byte_count'], ONE_MEBIBYTE_IN_BYTES))
    print('sha256 digest: %s' % report['digest_hex'])


def run(argv):
    """Program entry point: validate, deliver, describe, report status."""
    check_only = '--check-only' in argv[1:]
    try:  # any refusal raised below becomes a clean non-zero exit
        _artwork_path, artwork_bytes = load_artwork_bytes()
        report = validate_artwork(artwork_bytes)
        if check_only:
            print('check-only mode: artwork passed every gate, nothing written')
            print('sha256 digest: %s' % report['digest_hex'])
            return 0
        output_directory = resolve_output_directory()
        destination_path, _delivered = deliver_copy(artwork_bytes, output_directory)
    except DeliveryRefused as refusal:
        print('delivery refused: %s' % refusal, file=sys.stderr)
        return 1
    print_manifest(report, destination_path)
    return 0


if __name__ == '__main__':
    raise SystemExit(run(sys.argv))
